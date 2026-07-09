import os
import shutil
import traceback
from dotenv import load_dotenv

# Force local embedding model
os.environ["EMBEDDING_MODEL_NAME"] = "local"

# Load env variables
load_dotenv()

from app.utils.config import settings
from app.services.document_service import DocumentService
from app.utils.logging import logger

def main():
    print("=========================================")
    print("Starting Bulk Legal Document Ingestion")
    print("=========================================")
    
    # 1. Clean Chroma DB directory to avoid dimension mismatches or duplicates
    db_dir = os.path.abspath(settings.chroma_db_dir)
    print(f"Cleaning Chroma DB directory: {db_dir}")
    if os.path.exists(db_dir):
        try:
            shutil.rmtree(db_dir)
            print("Successfully deleted existing Chroma DB directory.")
        except Exception as e:
            print(f"Warning: Could not clear Chroma DB directory: {e}")
            
    # 2. Clean legal_documents upload directory to start fresh
    upload_dir = os.path.abspath("legal_documents")
    print(f"Cleaning legal_documents archive directory: {upload_dir}")
    if os.path.exists(upload_dir):
        try:
            shutil.rmtree(upload_dir)
            print("Successfully cleared legal_documents directory.")
        except Exception as e:
            print(f"Warning: Could not clear legal_documents directory: {e}")
            
    os.makedirs(upload_dir, exist_ok=True)

    # 3. Find files in target directories
    target_dirs = ["Acts and Policies", "Constitution of India", "Frequently Used Acts", "Guidelines"]
    supported_extensions = {".pdf", ".txt", ".md"}
    
    files_to_ingest = []
    for category_dir in target_dirs:
        abs_cat_dir = os.path.abspath(category_dir)
        if not os.path.exists(abs_cat_dir):
            print(f"Warning: Target directory '{category_dir}' does not exist. Skipping.")
            continue
            
        for root, _, files in os.walk(abs_cat_dir):
            for file in files:
                ext = os.path.splitext(file)[1].lower()
                if ext in supported_extensions:
                    full_path = os.path.join(root, file)
                    # Compute relative path from workspace root
                    rel_path = os.path.relpath(full_path, os.getcwd())
                    
                    # Generate a unique, collision-free filename by replacing path separators
                    # e.g., 'Guidelines\1.pdf' -> 'Guidelines__1.pdf'
                    # Replacing '\' or '/' with '__'
                    unique_name = rel_path.replace(os.sep, "__").replace("/", "__").replace("\\", "__")
                    
                    files_to_ingest.append({
                        "original_path": full_path,
                        "rel_path": rel_path,
                        "unique_name": unique_name
                    })

    total_files = len(files_to_ingest)
    print(f"Found {total_files} files to ingest.")
    print("=========================================")

    # Initialize DocumentService
    service = DocumentService()
    
    success_count = 0
    failed_files = []
    
    for idx, file_info in enumerate(files_to_ingest, 1):
        orig_rel = file_info["rel_path"]
        unique_name = file_info["unique_name"]
        orig_abs = file_info["original_path"]
        
        print(f"[{idx}/{total_files}] Ingesting: {orig_rel}...")
        print(f"           Unique name: {unique_name}")
        
        try:
            with open(orig_abs, "rb") as f:
                content = f.read()
                
            chunks_added = service.ingest_file(content, unique_name)
            success_count += 1
            print(f"           Success! Created {chunks_added} chunks.")
            
        except Exception as e:
            error_msg = str(e)
            print(f"           FAILED: {error_msg}")
            failed_files.append((orig_rel, error_msg))
            
    print("\n=========================================")
    print("Bulk Ingestion Completed Summary:")
    print(f"  - Total files processed: {total_files}")
    print(f"  - Successfully ingested: {success_count}")
    print(f"  - Failed/Skipped:       {len(failed_files)}")
    print("=========================================")
    
    if failed_files:
        print("\nFailed Files List:")
        for path, err in failed_files:
            print(f"  - {path}: {err}")
        print("=========================================")

if __name__ == "__main__":
    main()
