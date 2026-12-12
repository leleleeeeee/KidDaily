"""启动入口：python -m app.main"""

from . import db, service
from .config import Config
from .server import create_server


def main():
    config = Config.from_env()
    db.init_db(config.db_path)
    if config.reset_on_start:
        conn = db.connect(config.db_path)
        try:
            service.clear_history(conn)
        finally:
            conn.close()
        print("RESET_ON_START 已开启：做题历史已清空（仅用于测试）")
    server = create_server(config)
    print("KidDaily 已启动: http://%s:%d" % (config.host, config.port))
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
