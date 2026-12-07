# Vajra Super Market — demo ordering website

A Flask + SQLite demo with product catalogue, cart, checkout, order storage and a shopkeeper dashboard.

## Run on Android (Termux)

1. Install Python and unzip this project.
2. In Termux, enter the project folder.
3. Run:

```bash
pkg update
pkg install python
pip install -r requirements.txt
export ADMIN_PASSWORD='choose-a-strong-password'
export SECRET_KEY='replace-with-a-long-random-secret'
python app.py
```

4. Open `http://127.0.0.1:5000` in your phone browser.
5. Admin dashboard: `http://127.0.0.1:5000/admin`

Default demo admin password: `change-me` (change it before use).

## Configure WhatsApp

Set `SHOP_WHATSAPP` to the shop's verified WhatsApp number in international digits, without `+`, spaces or dashes. Example format: `91XXXXXXXXXX`.

```bash
export SHOP_WHATSAPP='91XXXXXXXXXX'
```

The checkout first saves the order in the local database, then shows a link for the customer to send the order details to the shop through WhatsApp. This is click-to-chat, not an unattended WhatsApp bot. Automated replies require the official WhatsApp Business Platform / Cloud API, Meta business setup, approved templates where applicable, and a public HTTPS deployment.

## Important before real launch

- All product names, images and prices are sample/demo content; verify and replace them with the shop's actual catalogue.
- The shop number is intentionally not hard-coded. Confirm the correct WhatsApp number with the owner.
- This is a development demo, not production-hardened. Before public deployment add CSRF protection, rate limiting, secure admin authentication, HTTPS, backups, input validation, privacy notice and appropriate access controls.
- `vajra.db` is created automatically on first run.
