import https from fastapi import FastAPI
from app.routers import user, auth, items

app = FastAPI()

app.include_router(user.router)
app.include_router(auth.router)
app.include_router(items.router)