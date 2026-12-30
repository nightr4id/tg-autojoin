# tg_join

Joins the Telegram channels found in a text file or URL. If the list has statuses, only ONLINE and VALID entries are used.

## Setup

1. `pip install -r requirements.txt`
2. Copy `config.example.txt` to `config.txt` and add your API_ID and API_HASH from https://my.telegram.org
3. `python tg_join.py`, then enter a file path (e.g. `list.txt`) or a URL

## Warning

- Automated joining can get your account limited or banned. Use a spare account.
- Many listed channels share stolen data. Do not download, open or use it.
- For security research and education only.

Never commit `config.txt` or `*.session`.
