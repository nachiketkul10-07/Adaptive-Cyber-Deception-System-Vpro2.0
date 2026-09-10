import sqlite3


class SystemDatabase:

    def __init__(self, database_path="data/adcs.db"):

        self.database_path = database_path

        self.create_tables()

    def create_tables(self):

        connection = sqlite3.connect(
            self.database_path
        )

        cursor = connection.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                username TEXT UNIQUE NOT NULL,

                role TEXT NOT NULL,

                department TEXT NOT NULL,

                device TEXT NOT NULL,

                location TEXT NOT NULL

            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS protected_files (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                filename TEXT UNIQUE NOT NULL,

                owner_department TEXT NOT NULL,

                sensitivity REAL NOT NULL,

                file_type TEXT NOT NULL

            )
        """)

        connection.commit()

        connection.close()

    def add_user(
        self,
        username,
        role,
        department,
        device,
        location
    ):

        connection = sqlite3.connect(
            self.database_path
        )

        cursor = connection.cursor()

        cursor.execute("""
            INSERT OR REPLACE INTO users
            (
                username,
                role,
                department,
                device,
                location
            )
            VALUES (?, ?, ?, ?, ?)
        """, (
            username,
            role,
            department,
            device,
            location
        ))

        connection.commit()

        connection.close()

    def add_file(
        self,
        filename,
        owner_department,
        sensitivity,
        file_type
    ):

        connection = sqlite3.connect(
            self.database_path
        )

        cursor = connection.cursor()

        cursor.execute("""
            INSERT OR REPLACE INTO protected_files
            (
                filename,
                owner_department,
                sensitivity,
                file_type
            )
            VALUES (?, ?, ?, ?)
        """, (
            filename,
            owner_department,
            sensitivity,
            file_type
        ))

        connection.commit()

        connection.close()

    def get_users(self):

        connection = sqlite3.connect(
            self.database_path
        )

        cursor = connection.cursor()

        cursor.execute("""
            SELECT
                id,
                username,
                role,
                department,
                device,
                location
            FROM users
            ORDER BY username
        """)

        rows = cursor.fetchall()

        connection.close()

        users = []

        for row in rows:

            users.append({
                "id": row[0],
                "username": row[1],
                "role": row[2],
                "department": row[3],
                "device": row[4],
                "location": row[5]
            })

        return users

    def get_files(self):

        connection = sqlite3.connect(
            self.database_path
        )

        cursor = connection.cursor()

        cursor.execute("""
            SELECT
                id,
                filename,
                owner_department,
                sensitivity,
                file_type
            FROM protected_files
            ORDER BY filename
        """)

        rows = cursor.fetchall()

        connection.close()

        files = []

        for row in rows:

            files.append({
                "id": row[0],
                "filename": row[1],
                "owner_department": row[2],
                "sensitivity": row[3],
                "file_type": row[4]
            })

        return files