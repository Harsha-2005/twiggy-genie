from collections.abc import Generator
from sqlalchemy.orm import Session
from app.db import SessionLocal

def get_db()->Generator[Session,None,None]:
    """
    Create a database session for one API request.
    The session is automatically closed after the request has completed.
    
     """
    db=SessionLocal()

    try:
        yield db
    finally:
        db.close()

    