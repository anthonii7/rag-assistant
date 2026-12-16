# Streamlit

## How Streamlit Works

Streamlit turns a Python script into a web app. You run it with `streamlit run app.py`. The most important thing to understand is that Streamlit re-runs the entire script from top to bottom every time the user interacts with a widget, like clicking a button or moving a slider. This makes simple apps very easy to write, but it means normal variables reset on every interaction.

## Widgets and Display

Widgets like `st.text_input`, `st.selectbox`, `st.slider`, `st.checkbox`, and `st.button` return their current value directly, so you can use it in the next line of code. Display functions include `st.title`, `st.header`, `st.write`, `st.markdown`, `st.dataframe` for tables, and `st.metric` for a big number with a label and an optional change value. Messages like `st.success`, `st.info`, `st.warning`, and `st.error` show colored boxes.

## Session State

`st.session_state` is a dictionary-like object that keeps values between re-runs. You initialize a value once with `if "count" not in st.session_state:` and then read and change it like a dictionary. Session state is how you keep a list of chat messages, a quiz score, or a logged in token while the user clicks around.

## Layout

`st.set_page_config` sets the page title, icon, and layout, and it must be the first Streamlit command. `st.sidebar` holds controls on the left side. `st.columns` splits the page into side by side sections, and `st.tabs` groups content into tabs. `st.expander` hides details until the user clicks to open them, which keeps long results tidy.

## Forms

`st.form` groups several widgets so the app only re-runs when the submit button is pressed instead of on every keystroke. This is useful for login screens and for adding records with several fields.

## Caching

`st.cache_data` stores the result of a function that returns data, like loading a CSV or calling an API, so it does not run again on every re-run with the same inputs. `st.cache_resource` is for things that should be created once and shared, like a database connection or a machine learning model. Loading an embedding model inside a cache_resource function means it loads once instead of every time the user clicks.

## Connecting to an API

A Streamlit frontend can talk to a FastAPI backend with the requests library. Keeping all the API calls in a separate api_client.py file keeps the UI code clean. After login, the token is saved in session state and sent in the Authorization header. If the API returns 401, the app clears the token and sends the user back to the login screen.

## Chat Interfaces

`st.chat_message` shows a message bubble for the user or the assistant, and `st.chat_input` gives a text box pinned to the bottom of the page. The message history is stored in session state and redrawn on every re-run. `st.spinner` shows a loading message while waiting for a response.
