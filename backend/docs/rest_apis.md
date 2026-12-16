# REST API Fundamentals

## What an API Is

An API is a set of rules that lets one program talk to another. A web API receives requests over HTTP and sends back responses, usually in JSON. REST is a common style for designing web APIs where everything is treated as a resource with its own URL, such as `/users` or `/users/5`.

## HTTP Methods

The method tells the server what you want to do with a resource. GET reads data and should never change anything. POST creates a new resource. PUT replaces an existing resource, and PATCH updates only some of its fields. DELETE removes it. Using the right method makes an API predictable, so other developers can guess how it works.

## Status Codes

Every response comes with a status code. Codes in the 200s mean success: 200 OK for a normal response, 201 Created after a POST, and 204 No Content after a delete with nothing to return. Codes in the 400s mean the client made a mistake: 400 Bad Request for invalid data, 401 Unauthorized when the user is not logged in, 403 Forbidden when they are logged in but not allowed, 404 Not Found when the resource does not exist, and 422 when the data has the wrong shape. Codes in the 500s mean the server broke.

## Requests and Responses

A request has a method, a URL, headers, and sometimes a body. Headers carry extra information like the content type or an authorization token. Query parameters come after a question mark in the URL and are used for things like filtering and pagination, for example `/tasks?completed=true&limit=10`. Path parameters are part of the URL itself, like the 5 in `/users/5`.

## Calling APIs from Python

The requests library makes HTTP calls simple. `requests.get(url)` returns a response object with `status_code` and a `json()` method that turns the body into a Python dictionary. You should always check the status code before using the data, and wrap calls in try and except to handle network errors and timeouts. Passing `timeout=10` stops a request from hanging forever if the server does not answer.

## Authentication Basics

Many APIs need to know who is calling. An API key is a secret string sent with each request, usually in a header. Keys should never be written directly in code or pushed to GitHub. Store them in environment variables or a .env file that is listed in .gitignore, and read them with `os.getenv`.

## Rate Limits and Pagination

Public APIs limit how many requests you can make in a time window. When you go over, the API returns 429 Too Many Requests. Large lists of results are split into pages, and the response tells you how to ask for the next page, either with a page number or a cursor. A good client loops through pages until there are no more results and waits when it hits a rate limit.
