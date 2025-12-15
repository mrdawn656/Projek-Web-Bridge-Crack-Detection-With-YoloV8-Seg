# Bridge Crack Detection Web (FastAPI + YOLOv8 Segmentation)

This project is a **FastAPI-based web API** for detecting and performing **segmentation of bridge cracks** using a **YOLOv8 Segmentation** model.

---

## 📌 Prerequisites

Make sure the following are installed:
- **Python 3.9 or newer**
- **Git**
- Operating System: Windows (the steps below focus on Windows users)

Check your Python version:
```bash
python --version
```

---

## 📥 Clone the Repository

```bash
git clone https://github.com/mrdawn656/Projek-Web-Bridge-Crack-Detection-With-YoloV8-Seg.git
cd Projek-Web-Bridge-Crack-Detection-With-YoloV8-Seg
```

---

## 🐍 Create a Virtual Environment (venv)

Using a virtual environment is **strongly recommended** to avoid conflicts with the global Python installation.

```bash
python -m venv venv
```

---

## 🔐 Activate Virtual Environment (Windows)

Windows may block script execution by default. Run the following command **once per terminal session**:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

Then activate the virtual environment:
```powershell
.\\venv\\Scripts\\activate
```

If successful, your terminal prompt will change to:
```text
(venv)
```

---

## ✅ Ensure Python Is NOT Global

Verify that VS Code / terminal is using Python from the virtual environment:

```bash
where python
```

Correct output example:
```text
...\\Projek-Web-Bridge-Crack-Detection-With-YoloV8-Seg\\venv\\Scripts\\python.exe
```

If it still points to the global Python installation, **do not proceed**.

---

## 🧩 If You Are Using VS Code (IMPORTANT)

When using **VS Code**, activating the virtual environment is not always enough. You must explicitly select the correct **Python Interpreter**.

### 🔄 Select Python Interpreter

1. Press **`Ctrl + Shift + P`**
2. Type and select:
   ```text
   Python: Select Interpreter
   ```
3. Choose:
   ```text
   .\\venv\\Scripts\\python.exe
   ```
4. Wait for VS Code to reload the environment

### 🔍 Verify in VS Code Terminal

Run:
```bash
where python
```

Make sure the output points to the `venv` directory.

---

### 🔄 Restart Python Language Server (If Needed)

If errors still occur (for example, `ModuleNotFoundError` even though dependencies are installed), restart the **Python Language Server**:

1. Press **`Ctrl + Shift + P`**
2. Select:
   ```text
   Python: Restart Language Server
   ```
3. Wait until the reload process completes

This step forces VS Code to reload the Python environment and apply the selected interpreter correctly.

---

## 📦 Install Dependencies

Make sure the virtual environment is active, then run:

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

Wait until all dependencies are installed successfully.

---

## 🌐 Run the Application

After everything is set up, start the FastAPI server with:

```bash
uvicorn app:app --reload --host 0.0.0.0 --port 8000
```

Explanation:
- `app` : Python file name (`app.py`)
- `app` : FastAPI application instance
- `--reload` : auto-reload during development

---

## 🔗 Access the Application

Open your browser:
- API root:
  ```
  http://localhost:8000
  ```
- Automatic API documentation (Swagger UI):
  ```
  http://localhost:8000/docs
  ```

---

## 📁 Important Notes

- The `venv/` folder is **not included** in the repository
- YOLO model files (`*.pt`) are **not required to be included** in the repo
- Make sure the model file is placed in the correct path as referenced in the code

---

## 🧠 Technologies Used

- FastAPI
- Uvicorn
- YOLOv8 Segmentation (Ultralytics)
- OpenCV
- NumPy

---

## ⚠️ Troubleshooting

**Execution Policy Error (Windows)**
```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

**ModuleNotFoundError**
```bash
pip install -r requirements.txt
```

**Port already in use**
```bash
uvicorn app:app --reload --port 8001
```

---

## 📄 License

This project is intended for **academic and educational purposes**.

