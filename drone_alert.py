#!/usr/bin/env python3
"""Мониторинг @radar_moscoww через t.me/s (без API ключей)."""
import asyncio, logging, os, re, time, json, traceback
import aiohttp


def _load_env(path: str = ".env") -> None:
    try:
        with open(path) as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                k, v = k.strip(), v.strip().strip('"').strip("'")
                if k and k not in os.environ:
                    os.environ[k] = v
    except FileNotFoundError:
        pass

_load_env()


logging.basicConfig(format="%(asctime)s %(levelname)s %(message)s",
                    level=getattr(logging, os.environ.get("LOG_LEVEL", "INFO").upper(), logging.INFO))
logger = logging.getLogger("drone-alert")

TG_TOKEN = os.environ.get("TG_TOKEN", "")
TG_CHAT_ID = os.environ.get("TG_CHAT_ID", "")
TG_API_URL = os.environ.get("TG_API_URL", "https://api.telegram.org").rstrip("/")
POLL_INTERVAL = int(os.environ.get("DRONE_POLL", "30"))  # секунд

# Районы для отслеживания
AREAS = [
    "пушкин", "ивантеев", "красноармей",
    "сергиев",
    "щелков", "фрязин",
    "королев", "мытищ",
]
CANCEL = ["отбой", "снята"]

_last_id = 0

async def send_alert(text: str):
    """Отправить уведомление через Telegram."""
    if not TG_TOKEN or not TG_CHAT_ID:
        logger.warning(f"Alert NOT SENT (no TG_TOKEN): {text[:200]}")
        return

    api = f"{TG_API_URL}/bot{TG_TOKEN}"
    try:
        async with aiohttp.ClientSession() as s:
            async with s.post(f"{api}/sendMessage", json={
                "chat_id": TG_CHAT_ID, "text": f"🚨 {text}", "parse_mode": "HTML",
            }, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                if resp.status == 200:
                    logger.info("Alert sent via TG")
                else:
                    logger.warning(f"TG failed: {resp.status} {await resp.text()[:200]}")
    except Exception as e:
        logger.error(f"TG error: {type(e).__name__}: {e}")


async def main():
    global _last_id
    if not TG_TOKEN or not TG_CHAT_ID:
        logger.critical("Нужны TG_TOKEN и TG_CHAT_ID")
        return

    logger.info(f"Мониторинг @radar_moscoww каждые {POLL_INTERVAL}с, районы: {AREAS}")
    async with aiohttp.ClientSession() as s:
        while True:
            try:
                async with s.get("https://t.me/s/radar_moscoww",
                                 params={"_": int(time.time())},
                                 headers={"Cache-Control": "no-cache", "Pragma": "no-cache"},
                                 timeout=aiohttp.ClientTimeout(total=15)) as resp:
                    if resp.status != 200:
                        logger.warning(f"HTTP {resp.status}")
                        await asyncio.sleep(POLL_INTERVAL)
                        continue
                    html = await resp.text()

                # Ищем блоки сообщений: <div class="tgme_widget_message_wrap"> ... </div>
                blocks = re.findall(
                    r'<div class="tgme_widget_message_wrap[^"]*">(.*?)</div>\s*<div class="tgme_widget_message_wrap',
                    html, re.DOTALL
                )
                if not blocks:
                    # Первый блок до закрытия
                    m = re.search(
                        r'<div class="tgme_widget_message_wrap[^"]*">(.*?)(?=<div class="tgme_widget_message_wrap|\Z)',
                        html, re.DOTALL
                    )
                    if m:
                        blocks = [m.group(1)]
                    else:
                        await asyncio.sleep(POLL_INTERVAL)
                        continue

                # Берём первые 5 сообщений
                new_found = 0
                for block in blocks[:5]:
                    # msg_id из data-post
                    id_m = re.search(r'data-post="[^/]+/(\d+)"', block)
                    msg_id = int(id_m.group(1)) if id_m else 0
                    if msg_id <= _last_id:
                        continue

                    # Текст сообщения
                    text_m = re.search(
                        r'<div class="tgme_widget_message_text[^"]*"[^>]*>(.*?)</div>',
                        block, re.DOTALL
                    )
                    text = text_m.group(1) if text_m else ""
                    text = re.sub(r'<br\s*/?>', '\n', text)
                    text = re.sub(r'<[^>]+>', '', text)
                    text = text.strip()

                    if not text:
                        continue

                    text_lower = text.lower()
                    new_found += 1

                    # Отбой
                    if any(w in text_lower for w in CANCEL) and ("бпла" in text_lower or "опасност" in text_lower):
                        logger.info(f"ОТБОЙ: {text[:200]}")
                        await send_alert(f"🟢 ОТБОЙ БПЛА\n\n{text}")

                    # Район
                    elif any(a in text_lower for a in AREAS):
                        logger.info(f"⚠️ БПЛА: {text[:200]}")
                        await send_alert(f"🔴 ОПАСНОСТЬ БПЛА\n\n{text}")

                if blocks:
                    id_m = re.search(r'data-post="[^/]+/(\d+)"', blocks[0])
                    _last_id = max(_last_id, int(id_m.group(1)) if id_m else 0)

                logger.debug(f"Проверено: {len(blocks)} блоков, новых: {new_found}, last_id={_last_id}")

            except Exception as e:
                logger.error(f"Poll error: {type(e).__name__}: {e}\n{traceback.format_exc()[:500]}")

            await asyncio.sleep(POLL_INTERVAL)


if __name__ == "__main__":
    asyncio.run(main())
