"""启动入口：python -m app.main"""

from . import db
from .config import Config
from .server import create_server


def main():
    config = Config.from_env()
    db.init_db(config.db_path)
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
