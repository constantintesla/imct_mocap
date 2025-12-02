# IMCT MoCap - Multi-Camera Motion Capture System

![Version](https://img.shields.io/badge/version-0.1.0-blue)
![Python](https://img.shields.io/badge/python-3.10+-green)
![License](https://img.shields.io/badge/license-MIT-blue)

Система захвата движений человека в реальном времени с использованием нескольких камер и 3D-реконструкции.

## 🎯 Возможности

- **Захват с нескольких камер** (3-8 камер)
  - USB веб-камеры
  - IP камеры (RTSP/HTTP)
  - Синхронизация временных меток
  
- **Детекция и трекинг**
  - YOLOv8 для детекции людей
  - MediaPipe для оценки позы (33 точки)
  - ByteTrack для трекинга между кадрами
  
- **3D Реконструкция**
  - Триангуляция из множественных видов
  - RANSAC для устойчивости к выбросам
  - Временное сглаживание
  - Ограничения длины костей
  
- **Экспорт**
  - BVH (для Blender, Maya, Unity)
  - GLB/GLTF (для веб и AR/VR)
  
- **Веб-интерфейс**
  - Просмотр камер в реальном времени
  - 3D визуализация скелета
  - Управление записью
  - Калибровка камер

## 📁 Структура проекта

```
imct_mocap/
├── backend/                    # Python FastAPI backend
│   ├── app/
│   │   ├── api/               # REST API и WebSocket
│   │   │   ├── routes/        # API маршруты
│   │   │   └── websocket.py   # WebSocket менеджер
│   │   ├── core/              # Захват видео
│   │   │   ├── video_capture.py
│   │   │   ├── camera_manager.py
│   │   │   └── sync.py
│   │   ├── detection/         # ML модели
│   │   │   ├── detector.py    # YOLO детектор
│   │   │   ├── pose_estimator.py  # MediaPipe
│   │   │   └── tracker.py     # ByteTrack
│   │   ├── reconstruction/    # 3D реконструкция
│   │   │   ├── triangulation.py
│   │   │   ├── pose_3d.py
│   │   │   └── skeleton.py
│   │   ├── export/            # Экспорт
│   │   │   ├── bvh_exporter.py
│   │   │   └── glb_exporter.py
│   │   ├── calibration/       # Калибровка камер
│   │   ├── config.py
│   │   └── main.py
│   └── requirements.txt
│
├── frontend/                   # React + Three.js
│   ├── src/
│   │   ├── components/        # React компоненты
│   │   ├── hooks/             # Custom hooks
│   │   ├── store.ts           # Zustand store
│   │   └── App.tsx
│   └── package.json
│
└── README.md
```

## 🚀 Быстрый старт

### Требования

- Python 3.10+
- Node.js 18+
- CUDA-совместимая видеокарта (рекомендуется)
- Минимум 2 камеры для 3D

### Установка Backend

```bash
cd backend

# Создать виртуальное окружение
python -m venv venv
source venv/bin/activate  # Linux/Mac
# или
.\venv\Scripts\activate   # Windows

# Установить зависимости
pip install -r requirements.txt

# Скачать модели (при первом запуске)
# YOLOv8 и MediaPipe загрузятся автоматически
```

### Установка Frontend

```bash
cd frontend

# Установить зависимости
npm install

# Для разработки
npm run dev

# Для production
npm run build
```

### Запуск

```bash
# Terminal 1: Backend
cd backend
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Terminal 2: Frontend (dev mode)
cd frontend
npm run dev
```

Откройте http://localhost:3000 в браузере.

## 📷 Калибровка камер

1. Распечатайте калибровочную доску ChArUco:
   - GET `/api/calibration/board-image`
   
2. Добавьте изображения для каждой камеры:
   - POST `/api/calibration/add-image/{camera_id}`
   
3. Запустите калибровку:
   - POST `/api/calibration/calibrate/{camera_id}`

## 🎮 API

### Камеры
- `GET /api/cameras/` - Список камер
- `POST /api/cameras/` - Добавить камеру
- `POST /api/cameras/{id}/start` - Запустить камеру
- `POST /api/cameras/{id}/stop` - Остановить камеру
- `GET /api/cameras/detect/usb` - Найти USB камеры

### Захват
- `POST /api/capture/initialize` - Инициализация ML моделей
- `POST /api/capture/start` - Начать захват
- `POST /api/capture/stop` - Остановить захват
- `POST /api/capture/record/start` - Начать запись
- `POST /api/capture/record/stop` - Остановить запись

### Экспорт
- `POST /api/export/recorded` - Экспортировать запись
- `GET /api/export/download/{filename}` - Скачать файл

### WebSocket
- `ws://localhost:8000/ws` - Все потоки данных
- `ws://localhost:8000/ws/video` - Только видео
- `ws://localhost:8000/ws/pose_2d` - 2D позы
- `ws://localhost:8000/ws/pose_3d` - 3D позы

## ⚙️ Конфигурация

Создайте `.env` файл в папке `backend`:

```env
MOCAP_DEBUG=true
MOCAP_HOST=0.0.0.0
MOCAP_PORT=8000

# ML настройки
MOCAP_DETECTION__MODEL=yolov8n.pt
MOCAP_DETECTION__DEVICE=cuda
MOCAP_DETECTION__CONFIDENCE_THRESHOLD=0.5

# 3D реконструкция
MOCAP_RECONSTRUCTION__MIN_CAMERAS=2
MOCAP_RECONSTRUCTION__REPROJECTION_THRESHOLD=10.0
```

## 🛠️ Разработка

### Backend (Python)
```bash
# Форматирование
black app/

# Линтер
ruff check app/

# Типы
mypy app/
```

### Frontend (TypeScript)
```bash
# Линтер
npm run lint

# Сборка
npm run build
```

## 📊 Производительность

| Компонент | GPU (RTX 3060) | CPU |
|-----------|----------------|-----|
| YOLO детекция | ~15ms | ~100ms |
| MediaPipe поза | ~10ms | ~30ms |
| Триангуляция | <1ms | <1ms |
| **Общий FPS** | **~30** | **~8** |

## 🤝 Contributing

1. Fork репозитория
2. Создайте feature branch (`git checkout -b feature/amazing`)
3. Commit изменения (`git commit -m 'Add amazing feature'`)
4. Push в branch (`git push origin feature/amazing`)
5. Откройте Pull Request

## 📄 Лицензия

MIT License - см. [LICENSE](LICENSE)

## 🙏 Благодарности

- [YOLOv8](https://github.com/ultralytics/ultralytics) - Детекция объектов
- [MediaPipe](https://mediapipe.dev/) - Оценка позы
- [Three.js](https://threejs.org/) - 3D визуализация
- [FastAPI](https://fastapi.tiangolo.com/) - Web framework

