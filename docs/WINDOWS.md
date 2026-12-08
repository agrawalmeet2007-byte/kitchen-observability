# Open Kitchen watch in VS Code on Windows

## Connect to the existing repository

You need desktop VS Code, Git for Windows and Python 3.11 or newer. Open a new terminal and check `git --version` and `py --version`. If either command is missing, install that program and restart VS Code.

1. In VS Code, press **Ctrl+Shift+P** and choose **Git: Clone**.
2. Paste the following address when prompted.

   ```text
   https://github.com/agrawalmeet2007-byte/kitchen-observability.git
   ```

3. Pick a parent folder such as Documents. Select **Open** when the clone finishes. The Explorer panel should show **run_demo.py**, **kitchen** and **tests** together.
4. Choose **File → Open Workspace from File** and select **Kitchen-Watch.code-workspace** inside the cloned folder. For debugging, install the recommended Python and Python Debugger extensions.
5. Press **Ctrl+Shift+B** to start the demo. The dashboard opens at [127.0.0.1:8080](http://127.0.0.1:8080/). Leave the terminal running. Use **Ctrl+C** to stop it before starting another copy.

Cloning downloads the files and saves the GitHub repository as a remote called `origin`. Check it with `git remote -v` in **Terminal → New Terminal**. You should see this project's GitHub URL. If you already cloned the project, open that folder and use **Source Control → Pull** to get updates. A ZIP download has no Git connection. Keep any edits you made in the ZIP folder and clone into a separate folder.

## Try it yourself

- Open **Server errors**, select the request ID, and find **503** in the JSON. Go back and open **Slow responses**. The slow request returned **201**. Compare the two durations.
- To run the tests, press **Ctrl+Shift+P** and choose **Tasks: Run Test Task**. You can also use `py -m unittest discover -s tests -v` from the project folder.
- To debug, stop the running demo. Set a breakpoint inside `metrics` in **kitchen/monitor.py** and press **F5**. Look at the number of rows and the sorted response times. Press **F5** again to continue or remove the breakpoint to let the server start.

## Save your own changes

Git tracks changes locally. A commit saves a version on your computer. A push sends that version to GitHub. VS Code is the editor you use to do these steps.

After running the demo, try adding your own observation to **docs/RETROSPECTIVE.md**. In **Source Control**, review the diff, stage just the file you edited, type a short description, and choose **Commit**. Use **Push** and sign in through GitHub when prompted. If Git asks for a name and email, use your own name and a verified GitHub email or the private noreply address shown in your GitHub email settings. Keep tokens and database files out of the commit.

## If something goes wrong

| Symptom | What to do |
| --- | --- |
| Terminal starts in your home folder | Open the project folder in VS Code. Run `dir` in a new terminal. You should see `run_demo.py`. |
| Python cannot find the module or asks for extra arguments | Run `py run_demo.py` from that folder. Avoid running an individual file inside **kitchen**. |
| You cannot find a database file | The launcher creates **demo.sqlite3** beside itself. Extract the entire project into a folder where you can save files. |
| Port 8080 is busy | Stop the first demo with Ctrl+C. Alternatively, in PowerShell run `$env:KITCHEN_PORT="8081"` and then `py run_demo.py` in the same terminal. |
| The browser stays closed | With the terminal still running, visit the address shown in the ready event. |
| You only want to read or edit the code | Open the [web editor](https://github.dev/agrawalmeet2007-byte/kitchen-observability). Use the desktop steps for Python and SQLite. |

For a quick start without VS Code, double-click **start-demo.cmd** in the extracted project.
