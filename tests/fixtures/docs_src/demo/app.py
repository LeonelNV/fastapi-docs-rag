from fastapi import FastAPI

app = FastAPI()


@app.get("/")
def root():
    # not a heading
    return {"ok": True}
