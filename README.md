# Dry Bean Analyzer

## Run in Visual Studio Code on Windows

1. Open the **Dry_Bean** folder in VS Code with **File → Open Folder**.
2. Press **Ctrl+Shift+P**, choose **Tasks: Run Task**, and select **Run Dry Bean Analyzer**. You can also run `python start_analyzer.py` in the integrated terminal.
3. The analyzer opens in your browser. If it stays in the terminal, open the local address printed there. It usually starts at `http://127.0.0.1:8765/` and uses another local port if that address is busy.
4. Keep the task terminal open during the demo. Press **Ctrl+C** in that terminal to stop the server when finished.

If the Training tab shows **Retry connection**, start the analyzer again and use the exact address in the terminal. An older browser tab can reconnect if the trainer starts at the same address. If the launcher picks a different port, switch to its new tab. VS Code Live Server and the HTML file on its own serve the interface for viewing, while live training requires the Python launcher above.

The launcher uses a project-local `.venv`. On another Windows computer, install Python **3.11, 3.12, or 3.13** and make it available in the terminal as `python`. Run the task once with internet access before your defense to set up its pinned packages. With dependencies installed, the model, example CSV, training data, and charts all work offline. **Start Analyzer.cmd** launches the same app outside VS Code.

## Use the analyzer

| Tab | What to do |
|---|---|
| **Single bean** | Use the prefilled example or enter the seven measurements. Select **Analyze** to see the predicted variety and the model’s scores. The app calculates the other nine features. |
| **CSV batch** | Try the sample or upload a CSV with one bean per row. Use the seven measurement columns from the example or all 16 input columns. Analyze the batch and download the predictions. |
| **Training** | Select **Build 200 trees** to see a real refit in batches of ten, using the selected configuration and the original 10,834 development beans. Scroll down to replay the six recorded validation folds and view the training curves. |

The prediction tabs use the verified embedded model. Live training builds a separate forest with the same settings. The full Grid Search, baseline comparison, and holdout evaluation are in the Colab notebook. Opening the HTML directly supports prediction and recorded charts. Use the VS Code task for live training.

## Project files

- `docs/` contains the three supplied PDFs, including the manuscript, defense workbook, and presentation reviewer.
- `notebooks/Dry_Bean_Colab.ipynb` contains the experiment, saved results, corrected export cell, and optional Colab demonstration. Upload it to Colab to retrain the full experiment.
- `analyzer/` contains the offline GUI, its local training server, the verified development split, configuration, and the example CSV.
