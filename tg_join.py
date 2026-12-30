# pip install telethon
import asyncio
import random
import re
import time
import urllib.request
from pathlib import Path

from telethon import TelegramClient, errors
from telethon.tl.functions.channels import JoinChannelRequest
from telethon.tl.functions.messages import ImportChatInviteRequest


DONE_FILE = Path("done.txt")  # processed entries; skipped on the next run
MAX_JOINS = 500              # max joins per run
DELAY = (10, 20)            # random delay (seconds)

PAUSE = 60                    # rest before retrying after a disconnect

ONLY = set()                  # optional: names to join; empty = whole list

LINK = re.compile(
    r"(?:(?:t|telegram)\.me/(?P<invite>\+|joinchat/)?|(?<![\w./])@)"
    r"(?P<name>[A-Za-z0-9_\-]+)"
)
STATUS = re.compile(r"\b(ONLINE|VALID|OFFLINE|EXPIRED)\b", re.I)


def load_config(path=Path(__file__).with_name("config.txt")):
    """Read API_ID and API_HASH from config.txt (KEY=VALUE lines)"""
    if not path.exists():
        raise SystemExit("config.txt not found. Copy config.example.txt to config.txt and fill it in.")
    cfg = {}
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        key, sep, value = line.partition("=")
        if sep:
            cfg[key.strip().upper()] = value.strip().strip("\"'")
    if not cfg.get("API_ID", "").isdigit() or not cfg.get("API_HASH"):
        raise SystemExit("Set a numeric API_ID and API_HASH in config.txt")
    return int(cfg["API_ID"]), cfg["API_HASH"]


def read_source(source):
    """Read text from a local file or an http(s) URL"""
    if source.startswith(("http://", "https://")):
        # turn a GitHub page link into its raw version
        source = re.sub(r"github\.com/([^/]+/[^/]+)/blob/", r"raw.githubusercontent.com/\1/", source)
        return urllib.request.urlopen(source, timeout=30).read().decode("utf-8", "replace")
    return Path(source).read_text(encoding="utf-8-sig", errors="replace")


def load_targets(source):
    """If the list has statuses, keep only ONLINE/VALID lines; otherwise keep all"""
    lines = read_source(source).splitlines()
    has_status = any(LINK.search(x) and STATUS.search(x) for x in lines)
    targets = {}
    for line in lines:
        if has_status:
            found = {w.upper() for w in STATUS.findall(line)}
            if not found & {"ONLINE", "VALID"} or found & {"OFFLINE", "EXPIRED"}:
                continue
        for m in LINK.finditer(line):
            if m["name"] != "c":
                targets[m["name"]] = bool(m["invite"])
    return targets


async def main(source):
    done = set(DONE_FILE.read_text().split()) if DONE_FILE.exists() else set()
    targets = {k: v for k, v in load_targets(source).items() if k not in done and (not ONLY or k in ONLY)}
    print(f"{len(targets)} targets remaining")

    joined = 0
    async with TelegramClient("session", *load_config()) as client:
        # public usernames first: invite links expire far more often
        for name, is_invite in sorted(targets.items(), key=lambda t: t[1]):
            pause = DELAY
            if joined >= MAX_JOINS:
                break
            try:
                if is_invite:
                    await client(ImportChatInviteRequest(name))
                else:
                    await client(JoinChannelRequest(name))
                joined += 1
                print(f"[+] Joined: {name}")
            except errors.UserAlreadyParticipantError:
                print(f"[=] Already a member: {name}")
            except errors.InviteRequestSentError:
                print(f"[~] Join request sent: {name}")
            except errors.InviteHashExpiredError:
                print(f"[x] Expired: {name}")
                pause = (5, 10)
            except errors.FloodWaitError as e:
                print(f"[!] Telegram rate limit: waiting {e.seconds} seconds...")
                await asyncio.sleep(e.seconds + 5)
                continue  # not saved to done.txt, retried on the next pass
            except errors.ChannelsTooMuchError:
                print("[!] Channel limit reached")
                break
            except ConnectionError:
                print("[!] Connection lost")
                break
            except Exception as e:
                print(f"[-] Error on {name}: {e}")
            with DONE_FILE.open("a") as f:
                f.write(name + "\n")
            await asyncio.sleep(random.uniform(*pause))

    print(f"Done. New joins: {joined}")
    return len(set(targets) - set(DONE_FILE.read_text().split() if DONE_FILE.exists() else []))


if __name__ == "__main__":
    source = input("List file path or URL: ").strip().strip("\"'")
    while True:
        try:
            if asyncio.run(main(source)) == 0:
                break
        except OSError as e:
            print(f"[!] Network error: {e}")
        print(f"Retrying in {PAUSE} seconds...")
        time.sleep(PAUSE)
