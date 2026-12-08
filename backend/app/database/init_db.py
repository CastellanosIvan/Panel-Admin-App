from app.database.connection import Base, engine

# Registrar todos los modelos de Alpha+
import app.models

def initialize_database():
    Base.metadata.create_all(bind=engine)
    print("Base de datos Alpha+ creada correctamente.")
    print("\nTablas registradas:")

    for table_name in Base.metadata.tables:
        print(f"- {table_name}")


if __name__ == "__main__":
    initialize_database()
