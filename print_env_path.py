import os
from dotenv import find_dotenv, load_dotenv

print("find_dotenv():", find_dotenv())
print("Current working directory:", os.getcwd())
print("Does .env exist in CWD?:", os.path.exists(".env"))

with open(".env", "r") as f:
    print(".env content from file:")
    print(f.read())
