
from sqlalchemy import text

import models
from evals.database import eval_engine

def initialize_database():
    # Verify database connection
    with eval_engine.connect() as connection:
        connection.execute(text("SELECT 1"))

    # Create all tables registered in models.Base
    models.Base.metadata.create_all(bind=eval_engine)

    print("Evaluation database initialized successfully!")
    print("Database: project0_eval_db")
    print("Tables created:")
    
    for table_name in models.Base.metadata.tables:
        print(f"- {table_name}")


if __name__ == "__main__":
    initialize_database()
