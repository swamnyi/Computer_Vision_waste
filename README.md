# SortWise · CSC447
Recognize a supported item shown to a webcam, including a photo on a phone. SortWise draws the model's detection box, confirms a stable prediction, asks any condition question, and gives one sorting instruction. The six-class training images and trained weights must be supplied by your team. The included station is an example.

## 1. Install on Windows
Extract the whole ZIP. Open the folder containing app.py in VS Code. In its terminal run these lines separately:
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```
Use a Python installation with Tkinter (check with python -m tkinter). The scanner runs on your laptop as a desktop application. Start with the laptop camera. A webcam and phone are sufficient for a live demonstration. Training can run on a more powerful machine; copy its best.pt file back to your laptop.

## 2. Collect and label
Use distinct physical objects, brands, lighting and backgrounds. Include photos of phone screens at different angles, empty desks, and unrelated objects. Record the original photo or object/session ID as the group folder name. Keep every view of that source and near-duplicates in one split. Choose roughly 70% training, 15% validation and 15% final test by group, with all six classes in each split. Aim for 100–150 varied photos per class as an initial collection goal; adjust after inspecting errors.

Create raw/train, raw/val and raw/test. Inside each create uniquely named group folders. Example paths:
```
raw/train/bottle_session_A/front.jpg
raw/train/bottle_session_A/side.jpg
raw/val/can_session_B/front.jpg
raw/test/bottle_session_C/new_phone.jpg
```
Use unique filename stems in each group (avoid photo.jpg and photo.png together). The above illustrates paths only; include all six classes in every split.

Run the annotator:
```powershell
.\.venv\Scripts\python.exe annotate.py
```
Drag a tight box around the item in the phone picture, press Enter, and type its class number in the terminal. Repeat for all supported items. Focus the image window and press Escape when done, then type y in the terminal to save. For a negative image press Escape immediately and confirm zero boxes. The tool skips previously labeled images; remove an incorrect corresponding .txt file to re-label that image.

Class IDs in order: 0 plastic_bottle, 1 metal_can, 2 cardboard_box, 3 banana_peel, 4 snack_wrapper, 5 paper_cup. Label visible items only. For example, a whole banana is outside the banana_peel class. Exported YOLO box labels from other tools also work: one .txt beside each image with rows of class_id center_x center_y width height, coordinates normalized to the range 0–1. Save negatives as empty .txt files.

## 3. Prepare, train, and evaluate
```powershell
.\.venv\Scripts\python.exe prepare.py
.\.venv\Scripts\python.exe train.py --epochs 40
```
Preparation checks group separation, exact duplicate images, box coordinates, missing labels and class coverage. It prints class counts and creates dataset/data.yaml with an absolute path; regenerate on the training machine if you move the project. Use --output dataset_v2 to preserve earlier data and pass --data dataset_v2/data.yaml to train.py. The first training run needs internet for the lecture's pretrained yolo26n.pt. You can also supply a locally obtained initialization checkpoint with --weights. Each run prints its best.pt path. Use the actual path printed; later runs may use a different folder.

Select epochs and scanner confidence using validation data. Include phone captures in the training set for your final version. For a comparison, train an ordinary-photo-only baseline, keeping the same validation/test sets. Once choices are final, evaluate the custom checkpoint:
```powershell
.\.venv\Scripts\python.exe train.py --test --weights runs/sortwise/weights/best.pt
```
The metrics summary includes per-class precision and recall. Keep the mAP50 score and confusion matrix. Also try 30 new phone pictures and 20 unsupported scenes. Record correct item, correct instruction, missed detection, false notification and time to first result separately. A confidence threshold reduces false notifications; an unknown object can still be classified incorrectly.

## 4. Run the scanner
```powershell
.\.venv\Scripts\python.exe app.py
```
Click Open model and camera and select the best.pt printed by train.py. Hold up one photo. Five agreeing frames in a seven-frame window confirm the item. A two-item scene asks you to center one. The confirmed frame freezes so you can read it. Answer any condition question. One completed result is written to SQLite. Press Scan next item before the next scan. If your webcam is device 1, run app.py --camera 1. Tune the default 0.55 threshold with --confidence. Close other camera apps if the camera cannot open. The bundled UI checks the custom weight class names before scanning.

## 5. Configure disposal guidance
Edit rules.json after reading the signs at the selected station. Keep the six class keys. Direct rules use destination. Conditional rules use question, yes and no; Unsure gives a station-check instruction. Keep the station name visible during the demo. A class identifies an item; visual recognition alone cannot establish a campus disposal rule.

## 6. Three-person demonstration
Member 1 presents labeling and split checks. Member 2 presents baseline, trained model and failure cases. Member 3 presents the camera interface, conditional routing and history. For a “You vs. SortWise” round ask the audience to choose a bin before scanning. Hold a can picture still for ten seconds and verify only one scan appears in history. Then request a new scan and present two items together.

## Course references
* CSC447_8_ObjectDetection.pdf, slides 3–5: YOLO boxes, classes and scores. Slides 9–15: Windows environment, Ultralytics YOLO26n, model classes and OpenCV webcam capture. app.py adapts the live detection flow to a six-class checkpoint.
* CSC447_3_OpenCV.pdf, slides 8–15 and 20: image loading, pixel channels, color conversion and resizing. annotate.py resizes annotation previews and app.py converts OpenCV frames for Tkinter display.
* CSC447_6_DeepLearning.pdf, slides 29–35: define classes, train, evaluate and test an unfamiliar image. train.py applies that workflow using transfer learning for detection.
* Our additions include grouped dataset validation, classification stability, editable bin rules, a condition prompt, and local scan history.
