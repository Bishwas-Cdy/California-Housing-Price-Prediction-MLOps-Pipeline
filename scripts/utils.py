from sqlalchemy import create_engine
import redis

def get_columnstore_engine():
    """
    Create SQLAlchemy connection to MariaDB ColumnStore.
    """

    username = "admin"
    password = "C0lumnStore!"
    host = "columnstore"
    port = 3306
    database = "housing_mlops"

    connection_string = (
        f"mysql+pymysql://{username}:{password}"
        f"@{host}:{port}/{database}"
    )

    return create_engine(connection_string)

def get_redis_client():
    return redis.Redis(
        host="redis",
        port=6379,
        db=0,
        decode_responses=True,
    )
