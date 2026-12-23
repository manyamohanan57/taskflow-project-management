
from fastapi import FastAPI

app = FastAPI(
    title="TaskFlow API",
    description="Project and Team Management System",
    version="1.0.0"
)


@app.get("/")
def root():
    return {"message": "TaskFlow API is running"}


@app.get("/health")
def health_check():
    return {"status": "healthy"}
