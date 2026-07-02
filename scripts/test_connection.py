from utils import get_columnstore_engine

engine = get_columnstore_engine()

with engine.connect() as conn:
    result = conn.execute("SHOW TABLES")

    print("\nTables in housing_mlops:\n")

    for row in result:
        print(row)
