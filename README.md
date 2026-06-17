# Drone Alert

Мониторинг канала [@radar_moscoww](https://t.me/radar_moscoww) через публичный t.me/s.

Отслеживает сообщения по заданным районам и отправляет оповещения в Telegram при объявлении/отбое опасности БПЛА.

## Установка

```bash
pip install aiohttp
cp .env.example .env
# заполнить TG_TOKEN, TG_CHAT_ID
python drone_alert.py
```

## Переменные `.env`

| Переменная | По умолчанию | Описание |
|-----------|-------------|---------|
| `TG_TOKEN` | — | Токен бота Telegram |
| `TG_CHAT_ID` | — | ID чата для уведомлений |
| `TG_API_URL` | https://api.telegram.org | URL API Telegram |
| `DRONE_POLL` | 30 | Интервал опроса (сек) |

## Как запустить как службу

```bash
sudo tee /etc/systemd/system/drone-alert.service > /dev/null <<EOF
[Unit]
Description=Drone Alert Monitor
After=network-online.target

[Service]
Type=simple
WorkingDirectory=/opt/drone-alert
ExecStart=/usr/bin/python3 /opt/drone-alert/drone_alert.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable --now drone-alert
```
