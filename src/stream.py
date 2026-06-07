import os
import threading
import time
from datetime import datetime

from flask import Flask, Response, jsonify, send_from_directory
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import CompressedImage
from rclpy.qos import QoSProfile, ReliabilityPolicy, HistoryPolicy 
from std_msgs.msg import String 


app = Flask(__name__)
latest_frame = None
history_events = []  

LOG_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "detections")
MANOMETER_LIMIT = 40

HTML_PAGE = f"""
<!DOCTYPE html>
<html lang="pt-BR">
<head>
    <meta charset="UTF-8">
    <title>AVANT - Manometer Debug</title>
    <style>
        body {{ font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background: #111; color: white; margin: 0; display: flex; flex-direction: column; height: 100vh; overflow: hidden; }}
        .header {{ padding: 15px; background: #1a1a1a; text-align: center; font-size: 1.5rem; border-bottom: 2px solid #333; }}
        .limit-alert {{ color: #ffeb3b; font-weight: bold; }}
        .main-content {{ flex: 1; display: flex; justify-content: center; align-items: center; overflow: hidden; position: relative; background: #000; }}
        .stream-img {{ max-width: 100%; max-height: 100%; object-fit: contain; }}
        
        /* Carrossel */
        .carousel-container {{ background: #1a1a1a; padding: 15px; border-top: 2px solid #333; display: flex; flex-direction: column; align-items: center; }}
        .carousel-title {{ margin: 0 0 10px 0; font-size: 1rem; color: #aaa; }}
        .carousel {{ display: flex; gap: 15px; min-height: 120px; justify-content: center; align-items: center; }}
        .carousel img {{ height: 120px; border-radius: 5px; cursor: pointer; border: 2px solid transparent; transition: 0.2s; object-fit: cover; background: #333; }}
        .carousel img:hover {{ border-color: #ffeb3b; transform: scale(1.05); }}
        
        /* Modal (Zoom) */
        .modal {{ display: none; position: fixed; top: 0; left: 0; width: 100vw; height: 100vh; background: rgba(0,0,0,0.85); justify-content: center; align-items: center; z-index: 1000; }}
        .modal img {{ max-width: 90%; max-height: 90%; border-radius: 8px; box-shadow: 0 5px 15px rgba(0,0,0,0.5); }}
        .close-btn {{ position: absolute; top: 20px; right: 30px; font-size: 40px; color: white; cursor: pointer; transition: 0.2s; }}
        .close-btn:hover {{ color: #ffeb3b; }}
        
        /* Histórico */
        .history-container {{ background: #1a1a1a; padding: 15px; border-top: 2px solid #333; display: flex; flex-direction: column; align-items: center; max-height: 200px; overflow-y: auto; }}
        .history-title {{ margin: 0 0 10px 0; font-size: 1rem; color: #aaa; }}
        .history-list {{ display: flex; flex-direction: column; gap: 5px; width: 100%; }}
        .history-item {{ padding: 8px 12px; background: #222; border-left: 4px solid; border-radius: 3px; font-size: 0.9rem; }}
        .history-item.within {{ border-color: #4caf50; color: #4caf50; }}
        .history-item.exceeded {{ border-color: #f44336; color: #f44336; }}
    </style>
</head>
<body>
    <div class="header">
        Visão do Manômetro | Limite de Pressão: <span class="limit-alert">{MANOMETER_LIMIT}</span>
    </div>
    
    <div class="main-content">
        <img src="/stream.mjpg" class="stream-img" alt="Stream YOLO/Manômetro">
    </div>
    
    <div class="carousel-container">
        <h3 class="carousel-title">Waypoints Capturados (Logs)</h3>
        <div class="carousel" id="carousel">
            <!-- As imagens serão injetadas aqui pelo JS -->
        </div>
    </div>

    <div class="history-container">
        <h3 class="history-title">Histórico de Detecção (Dentro/Fora do Limite)</h3>
        <div class="history-list" id="history-list">
            <!-- O histórico será injetado aqui pelo JS -->
        </div>
    </div>

    <div class="modal" id="modal" onclick="closeModal()">
        <span class="close-btn">&times;</span>
        <img id="modal-img" src="" onclick="event.stopPropagation()">
    </div>

    <script>
        let currentImagesCount = 0;

        function openModal(src) {{
            document.getElementById('modal-img').src = src;
            document.getElementById('modal').style.display = 'flex';
        }}

        function closeModal() {{
            document.getElementById('modal').style.display = 'none';
        }}

        async function fetchImages() {{
            try {{
                const response = await fetch('/api/images');
                const images = await response.json();
                
                // Atualiza o carrossel apenas se houver uma nova imagem
                if (images.length !== currentImagesCount) {{
                    currentImagesCount = images.length;
                    const carousel = document.getElementById('carousel');
                    carousel.innerHTML = ''; // Limpa antes de repopular
                    
                    images.forEach(src => {{
                        const img = document.createElement('img');
                        // Adiciona um timestamp para evitar que o navegador use cache antigo
                        const imgSrc = src + '?t=' + new Date().getTime();
                        img.src = imgSrc;
                        img.onclick = () => openModal(imgSrc);
                        carousel.appendChild(img);
                    }});
                }}
            }} catch (e) {{
                console.error("Erro ao buscar imagens de log:", e);
            }}
        }}

        // Inicia a verificação a cada 2 segundos
        setInterval(fetchImages, 2000);
        fetchImages(); // Chamada inicial
        
        async function fetchHistory() {{
            try {{
                const response = await fetch('/api/history');
                const events = await response.json();
                const historyList = document.getElementById('history-list');
                historyList.innerHTML = ''; // Limpa antes de repopular
                
                // Exibe os últimos 10 eventos em ordem reversa (mais recentes no topo)
                events.slice(-10).reverse().forEach(event => {{
                    const item = document.createElement('div');
                    item.className = 'history-item ' + (event.status === 'within' ? 'within' : 'exceeded');
                    const statusText = event.status === 'within' ? '✓ DENTRO' : '✗ FORA';
                    item.textContent = `${{event.timestamp}} - ${{statusText}}`;
                    historyList.appendChild(item);
                }});
            }} catch (e) {{
                console.error("Erro ao buscar histórico:", e);
            }}
        }}
        
        // Atualiza o histórico a cada 1 segundo
        setInterval(fetchHistory, 1000);
        fetchHistory(); // Chamada inicial
    </script>
</body>
</html>
"""

@app.get("/")
def index():
    return HTML_PAGE

@app.get("/stream.mjpg")
def stream():
    return Response(frames(), mimetype="multipart/x-mixed-replace; boundary=frame")

@app.get("/api/images")
def list_images():
    images = []
    if os.path.exists(LOG_DIR):
        files = sorted([f for f in os.listdir(LOG_DIR) if f.startswith("manometer_") and f.endswith(".jpg")])
        images = [f"/logs/{f}" for f in files]
    return jsonify(images)

@app.get("/logs/<filename>")
def get_log_image(filename):
    return send_from_directory(LOG_DIR, filename)

@app.get("/api/history")
def get_history():
    return jsonify(history_events)

def frames():
    while True:
        if latest_frame is None:
            time.sleep(0.1)
            continue
        yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + latest_frame + b"\r\n"
        time.sleep(0.03)

class WebStreamNode(Node):
    def __init__(self):
        super().__init__("web_stream")
        self.declare_parameter("topic", "debug/manometer")
        self.declare_parameter("status_topic", "manometer_status")
        self.declare_parameter("host", "0.0.0.0")
        self.declare_parameter("port", 8080)
        qos_profile = QoSProfile(
            reliability=ReliabilityPolicy.BEST_EFFORT, 
            history=HistoryPolicy.KEEP_LAST,
            depth=10
        )

        topic = self.get_parameter("topic").value
        status_topic = self.get_parameter("status_topic").value
        host = self.get_parameter("host").value
        port = self.get_parameter("port").value

        self.create_subscription(CompressedImage, topic, self.frame_callback, qos_profile)
        self.create_subscription(String, status_topic, self.status_callback, qos_profile)
        
        os.makedirs(LOG_DIR, exist_ok=True)

        threading.Thread(
            target=lambda: app.run(host=host, port=port, threaded=True, use_reloader=False),
            daemon=True,
        ).start()
        self.get_logger().info(f"Stream em http://{host}:{port}/ usando {topic}")

    def frame_callback(self, msg):
        global latest_frame
        latest_frame = bytes(msg.data)

    def status_callback(self, msg):
        global history_events
        status = msg.data  # "within" ou "exceeded"
        timestamp = datetime.now().strftime("%H:%M:%S")
        history_events.append({"timestamp": timestamp, "status": status})
        self.get_logger().info(f"Status registrado: {status} às {timestamp}")

def main(args=None):
    rclpy.init(args=args)
    node = WebStreamNode()
    try:
        rclpy.spin(node)
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()

if __name__ == "__main__":
    main()