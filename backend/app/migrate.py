"""Explicit operator-only schema initialization; runtime services never migrate in cloud mode."""
from app.database import initialize_database
if __name__=='__main__':initialize_database()
