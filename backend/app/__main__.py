import uvicorn

from app.config import get_settings

if __name__ == "__main__":
    s = get_settings()
    uvicorn.run("app.main:app_factory", factory=True, host="0.0.0.0", port=s.port, log_config=None,
                proxy_headers=True, forwarded_allow_ips="127.0.0.1")
