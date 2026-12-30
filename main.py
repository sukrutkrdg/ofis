import threading
import webbrowser

import uvicorn

if __name__ == "__main__":
    adres = "http://127.0.0.1:8400"
    print(f"Ajan Ofisi açılıyor: {adres}  (kapatmak için Ctrl+C)")
    threading.Timer(6, webbrowser.open, [adres]).start()
    uvicorn.run("ofis.sunucu:app", host="127.0.0.1", port=8400, log_level="warning")
