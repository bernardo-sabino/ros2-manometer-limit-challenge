  #!/usr/bin/env python3
# Imports dos módulos básicos do ROS2
import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy, HistoryPolicy 
 
# Imports da Visão Computacional e YOLO
import cv2
import numpy as np
from cv_bridge import CvBridge
from ultralytics import YOLO

# Interfaces
from sensor_msgs.msg import CameraInfo
from sensor_msgs.msg import CompressedImage
from std_srvs.srv import Empty
from std_msgs.msg import String

# Módulos Python
import math
import os
from std_msgs.msg import Bool

class ManometerNode(Node):
    """
    Nó de Visão Computacional para leitura de manômetros integrado com YOLO Pose (Keypoints)
    """
    def __init__(self):
        super().__init__("manometer_vision_node")

        qos_profile = QoSProfile(
            reliability=ReliabilityPolicy.BEST_EFFORT, 
            history=HistoryPolicy.KEEP_LAST,
            depth=10
        )
        
        try:
            script_dir = os.path.dirname(os.path.abspath(__file__))
            workspace_dir = os.path.dirname(script_dir)
            model_path = os.path.join(workspace_dir, 'models', 'gauge-detector.pt')
            self.model = YOLO(model_path, task='pose')
            self.get_logger().info(f"Modelo carregado com sucesso de: {model_path}")

        except Exception as e:
            self.get_logger().error(f"Erro ao carregar modelo: {e}")

        # Subscribers
        self.camera_info = self.create_subscription(CameraInfo, "/camera_info", self.camera_settings, qos_profile)
        self.image_subscription = self.create_subscription(CompressedImage, "/image_raw/compressed", self.image_processing, qos_profile)
        
        # Publishers
        self.reach_manometer = self.create_publisher(Bool, '/manometer_reached', qos_profile)
        self.debug_manometer = self.create_publisher(CompressedImage, '/debug/manometer', qos_profile)
        self.manometer_status = self.create_publisher(String, '/manometer_status', qos_profile)

        # Clients
        self.out_of_boundary = self.create_client(Empty, "/out_of_boundary")
        self.in_boundary = self.create_client(Empty, "/in_boundary")

        # Variáveis de Controle
        self.bridge = CvBridge()
        self.resolution = (0,0)
        self.value_angle = {0: 325, 20: 268, 40: 212, 60: 151, 80:86, 100: 30}
        self.declare_parameter("manometer_limit", 40)
        self.waiting_time = 7.0
        self.confiability = 0.8
        
        # Inicialização do sistema
        self.task_completed = False
        self.manometers_count = 0
        self.time_last_detection = None 
        
        # Showcase & Lock
        self.final_snapshot = None
        self.last_angle = None
        self.stability_counter = 0
        self.STABILITY_THRESHOLD = 1
        self.ANGLE_TOLERANCE = 5.0 

        self.total_frames_processed = 0
        self.detection_failures = 0

        self.get_logger().info("Nó do manômetro inicializado.")
        self.get_logger().info(f"Limite definido: {self.get_parameter('manometer_limit').get_parameter_value().integer_value}")

    def camera_settings(self, raw_data: CameraInfo):
        self.resolution = (raw_data.width, raw_data.height)

    def call_alert_service(self, is_out: bool):
        """Chama o serviço apenas uma vez após o snapshot."""
        client = self.out_of_boundary if is_out else self.in_boundary
        msg_status = "FORA" if is_out else "DENTRO"
        if client.service_is_ready():
            request = Empty.Request()
            client.call_async(request)
            self.get_logger().info(f"Manômetro {msg_status} do limite.")
        else:
            self.get_logger().warn(f"Serviço indisponível. Status seria: {msg_status}")

    def publish_debug_image(self, frame):
        """Publica a imagem debug como CompressedImage."""
        try:
            compressed_msg = self.bridge.cv2_to_compressed_imgmsg(frame, dst_format='jpeg')
            self.debug_manometer.publish(compressed_msg)
        except Exception as e:
            self.get_logger().error(f"Erro ao publicar imagem debug: {e}")

    def angle_calculation(self, center, base, tip):
        """
        Calcula o ângulo relativo da agulha normalizado pela base.
        """
        xc, yc = center
        xb, yb = base
        xp, yp = tip

        theta_b = math.atan2(-(yb - yc), xb - xc)
        theta_p = math.atan2(-(yp - yc), xp - xc)

        angle = math.degrees(theta_p - theta_b)
        return angle % 360.0

    def image_processing(self, raw_data: CompressedImage):
        try:
            frame = self.bridge.compressed_imgmsg_to_cv2(raw_data, "bgr8")

            if self.task_completed:
                if self.final_snapshot is not None:
                    display_frame = self.final_snapshot.copy()
                    elapsed_time = (self.get_clock().now() - self.time_last_detection).nanoseconds / 1e9
                    remaining_time = max(0, self.waiting_time - elapsed_time)
                    
                    cv2.putText(display_frame, f"Aguardando: {remaining_time:.1f}s", (10, 230), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 165, 255), 2)
                    self.publish_debug_image(display_frame)

                    if elapsed_time >= self.waiting_time:
                        msg = Bool()
                        msg.data = False
                        self.get_logger().info("O manômetro ainda não foi encontrado.")
                        self.reach_manometer.publish(msg)                        
                        self.task_completed = False
                        self.stability_counter = 0
                        self.last_angle = None
                        self.final_snapshot = None
                        self.time_last_detection = None
                        self.total_frames_processed = 0
                        self.detection_failures = 0
                        self.get_logger().info(f"{self.waiting_time} segundos concluídos. Iniciando busca pelo próximo manômetro.")
                return
                
            self.total_frames_processed += 1
            detection_success = False 

            results = self.model.predict(frame, conf=self.confiability, verbose=False)
            debug_view = frame.copy()
            foto = frame.copy()
            
            for r in results:
                if r.boxes is not None:
                    for box in r.boxes:
                        x1, y1, x2, y2 = box.xyxy[0].cpu().numpy().astype(int)
                        conf = box.conf[0].cpu().item()
                        
                        cv2.rectangle(debug_view, (x1, y1), (x2, y2), (255, 0, 0), 2) 
                        cv2.putText(debug_view, f"Gauge: {conf:.2f}", (x1, y1 - 10), 
                                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 0, 0), 2)
                        
                if r.keypoints is not None and len(r.keypoints.xy) > 0:
                    kpts = r.keypoints.xy[0].cpu().numpy()
                    
                    if len(kpts) >= 3:
                        center = kpts[0]
                        base = kpts[1]
                        tip = kpts[2]
                        
                        if center[0] != 0 and base[0] != 0 and tip[0] != 0:
                            detection_success = True
                            
                            angle = self.angle_calculation(center, base, tip)
                            defined_limit = self.get_parameter("manometer_limit").get_parameter_value().integer_value
                            
                            is_out = False
                            if defined_limit in self.value_angle:
                                needle_sect = (self.value_angle[0] - angle) % 360
                                limit_sect = (self.value_angle[0] - self.value_angle[defined_limit]) % 360
                                if needle_sect > limit_sect: 
                                    is_out = True

                            color = (0, 0, 255) if is_out else (0, 255, 0)
                            cx, cy = int(center[0]), int(center[1])
                            px, py = int(tip[0]), int(tip[1])
                                                        
                            cv2.putText(debug_view, f"Angulo: {int(angle)}", (10, 50), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
                            cv2.putText(debug_view, f"{'Fora' if is_out else 'Dentro'} (Lim: {defined_limit})", (10, 80), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
                            
                            if self.last_angle is not None and abs(angle - self.last_angle) < self.ANGLE_TOLERANCE:
                                self.stability_counter += 1
                            else:
                                self.stability_counter = 0
                                
                            self.last_angle = angle
                            
                            if self.stability_counter >= self.STABILITY_THRESHOLD:
                                msg = Bool()
                                msg.data = True
                                self.get_logger().info("Manômetro encontrado.")
                                self.reach_manometer.publish(msg)
                                
                                status_msg = String()
                                status_msg.data = "exceeded" if is_out else "within"
                                self.manometer_status.publish(status_msg)
                                
                                self.task_completed = True
                                self.manometers_count += 1
                                self.time_last_detection = self.get_clock().now() 
                                
                                radius = int(math.sqrt((cx - px)**2 + (cy - py)**2) * 1.1)
                                self.final_snapshot = debug_view.copy()
                                
                                script_dir = os.path.dirname(os.path.abspath(__file__))
                                workspace_dir = os.path.dirname(script_dir)
                                save_dir = os.path.join(workspace_dir, 'detections')
                                os.makedirs(save_dir, exist_ok=True)
                                save_file_path = os.path.join(save_dir, f'manometer_{self.manometers_count}.jpg')
                                cv2.imwrite(save_file_path, foto)
                                self.call_alert_service(is_out)
            
            if not detection_success:
                self.detection_failures += 1
                self.stability_counter = 0

            self.publish_debug_image(debug_view)

        except Exception as e:
            self.get_logger().error(f"Erro no processamento da imagem: {e}")

def main(args=None):
    rclpy.init(args=args)
    node = ManometerNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt: 
        pass
    finally:
        node.destroy_node()
        cv2.destroyAllWindows()
        rclpy.shutdown()

if __name__ == "__main__":
    main()