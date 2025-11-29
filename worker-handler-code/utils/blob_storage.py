from azure.storage.blob import BlobServiceClient, generate_blob_sas, BlobSasPermissions
import os
import shutil
import tempfile
from datetime import datetime, timedelta
from strands import tool

blob_service = BlobServiceClient.from_connection_string(os.getenv("BLOB_CONN_STR"))
container = blob_service.get_container_client(os.getenv("BLOB_CONTAINER"))

@tool
def upload_session_to_blob(session_temp_dir: str) -> str:
    """
    Upload entire session output directory to Azure Blob Storage as a zip file.
    Returns a SAS URL with temporary access (24 hours).
    
    Args:
        session_temp_dir: Full path to the session's temporary output directory
    
    Returns:
        SAS URL where the zip file can be accessed for 24 hours
    """
    try:
        # Extract session ID from path
        session_id = session_temp_dir.split(os.sep)[-2]
        
        # Create zip file of the session directory
        temp_zip = tempfile.mktemp(suffix='.zip')
        zip_filename = f"{session_id}-outputs"
        shutil.make_archive(temp_zip.replace('.zip', ''), 'zip', session_temp_dir)
        
        # Generate unique blob name
        blob_name = f"session-outputs/{session_id}.zip"
        
        # Upload zip file to blob
        with open(f"{temp_zip.replace('.zip', '')}.zip", 'rb') as data:
            container.upload_blob(blob_name, data, overwrite=True)
        
        # Clean up temp zip
        os.remove(f"{temp_zip.replace('.zip', '')}.zip")
        
        # Generate SAS token for 24-hour access
        sas_token = generate_blob_sas(
            account_name=blob_service.account_name,
            container_name=os.getenv("BLOB_CONTAINER"),
            blob_name=blob_name,
            account_key=blob_service.credential.account_key,
            permission=BlobSasPermissions(read=True),
            expiry=datetime.utcnow() + timedelta(hours=24)
        )
        
        # Return blob URL with SAS token
        blob_url = f"{os.getenv('BLOB_BASE_URL')}/{os.getenv('BLOB_CONTAINER')}/{blob_name}?{sas_token}"
        return blob_url
        
    except Exception as e:
        return f"Error uploading to blob: {str(e)}"