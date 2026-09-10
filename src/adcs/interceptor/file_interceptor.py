from pathlib import Path


class FileInterceptor:

    def __init__(self, protected_folder="data/originals"):

        self.protected_folder = Path(protected_folder).resolve()

    def validate_file(self, filename):

        requested_file = (self.protected_folder / filename).resolve()

        # Make sure the requested file stays inside the protected folder
        if self.protected_folder not in requested_file.parents:
            raise PermissionError("Invalid file path")

        if not requested_file.exists():
            raise FileNotFoundError("File does not exist")

        if not requested_file.is_file():
            raise FileNotFoundError("Requested path is not a file")

        return requested_file

    def intercept(self, filename, username="unknown", device="unknown"):

        file_path = self.validate_file(filename)

        access_request = {
            "username": username,
            "device": device,
            "filename": filename,
            "file_path": str(file_path)
        }

        print()
        print("======================================")
        print("FILE ACCESS REQUEST")
        print("======================================")
        print("User   :", username)
        print("Device :", device)
        print("File   :", filename)
        print("======================================")

        return access_request