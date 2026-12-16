# FastAPI Development

## Why FastAPI

FastAPI is a Python framework for building APIs. It uses type hints to validate data automatically and generates interactive documentation at `/docs` without any extra work. You run it with uvicorn, for example `uvicorn app.main:app --reload`, where reload restarts the server whenever you save a file.

## Routes

A route connects a URL and method to a Python function. The decorator `@app.get("/tasks")` makes the function below it run when someone sends a GET request to /tasks. Path parameters are declared in the URL with curly braces and as function parameters with a type, like `task_id: int`. If the caller sends text where an int is expected, FastAPI returns a 422 error for you.

## Pydantic Models

Pydantic models describe the shape of the data. A TaskCreate model might require a title string and allow an optional description. When a request comes in, FastAPI checks the body against the model and rejects it if fields are missing or have the wrong type. It is common to have separate models for creating, updating, and returning data so that fields like the id or a hashed password are never accepted from or sent to the user by mistake. Field constraints like `min_length` add extra rules.

## Dependency Injection

`Depends` lets a route ask for something it needs, like a database session or the current logged in user, without creating it itself. FastAPI calls the dependency function first and passes the result into the route. A `get_db` dependency usually opens a session, yields it to the route, and closes it afterward in a finally block. This keeps routes short and makes testing easier because dependencies can be swapped out.

## Organizing a Project

As an API grows, routes are split into routers by topic, such as an auth router and a tasks router, and included in the main app with `app.include_router`. Database models, Pydantic schemas, and helper functions each get their own file. A clear structure makes it easier to find code and keeps each file focused on one job.

## Authentication with JWT

Passwords are hashed with bcrypt before they are saved, so the real password is never stored. At login, the API checks the password against the hash and, if it matches, creates a JWT, which is a signed token holding the user's id and an expiration time. The client sends that token in the Authorization header as a Bearer token on every request. A dependency decodes the token, checks the signature and expiration, and loads the user. If anything is wrong it returns 401 Unauthorized. OAuth2PasswordBearer tells FastAPI where the login route is so the docs page can show an Authorize button.

## Testing

FastAPI's TestClient lets you call your routes in pytest without starting a server. Tests usually use a separate test database so they never touch real data. A good test suite checks the happy path, missing or invalid data, unauthorized requests, and trying to access another user's data.

## CORS

When a frontend running on one port calls an API on another port, the browser blocks it unless the API allows it. CORSMiddleware lists which origins are allowed to make requests.
