# Python Fundamentals

## Variables and Data Types

A variable is a name that points to a value. Python figures out the type on its own, so you can write `age = 30` without saying it is an integer. The basic types are int for whole numbers, float for decimals, str for text, and bool for True or False. You can check a type with `type(value)` and convert between types with `int()`, `float()`, and `str()`. A common mistake is reading a number with `input()` and forgetting that input always returns a string, so you have to convert it before doing math.

## Lists, Tuples, and Dictionaries

A list holds an ordered group of items in square brackets, like `scores = [90, 85, 77]`. Lists can be changed: you can append, remove, and sort items. A tuple looks similar but uses parentheses and cannot be changed after it is created, which makes it useful for values that should stay fixed, like a pair of coordinates. A dictionary stores key and value pairs, like `user = {"name": "Ana", "age": 25}`. You look up a value by its key, and dictionaries are the most common way to represent a record of data in Python. A set holds unique values only, so it is a quick way to remove duplicates from a list.

## Conditionals and Loops

An if statement runs a block of code only when a condition is true. You can add elif for more conditions and else for everything that did not match. A for loop goes through each item in a list, string, or range. A while loop keeps running as long as its condition stays true, so you need to make sure something inside the loop eventually makes the condition false, or the loop will never end. The `break` keyword exits a loop early and `continue` skips to the next pass.

## Functions

A function is a reusable block of code defined with `def`. It can take parameters and send back a result with `return`. Good functions do one job and have a clear name, like `calculate_total` instead of `do_stuff`. Default parameter values let a caller skip an argument, for example `def greet(name, greeting="Hello")`. A docstring is a string right under the def line that explains what the function does, what it takes, and what it returns. Docstrings show up when you call `help()` on the function.

## Scope

Variables created inside a function only exist inside that function. This is called local scope. Variables created at the top of a file are global. Reading a global inside a function works, but changing it requires the `global` keyword, which is usually a sign the code should pass the value as a parameter instead.

## Error Handling

When something goes wrong Python raises an exception, like ValueError when converting "abc" to an int, or KeyError when a dictionary key does not exist. A try and except block catches the exception so the program can handle it instead of crashing. You should catch the specific exception you expect rather than a bare except, because a bare except can hide real bugs. The finally block runs no matter what, which is useful for cleanup like closing a file.
