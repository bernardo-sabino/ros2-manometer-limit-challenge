import glob
import sys
import cv2
import rclpy
from rclpy._rclpy_pybind11 import RCLError
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from sensor_msgs.msg import Image, CompressedImage
from cv_bridge import CvBridge


class CameraPublisher(Node):
    def __init__(self):
        super().__init__("camera_publisher")
        self.bridge = CvBridge()
        self.pub_raw = self.create_publisher(Image, "image_raw", 10)
        self.pub_compressed = self.create_publisher(CompressedImage, "image_raw/compressed", 10)\

        self.cap = self.open_camera()
        if not self.cap.isOpened():
            self.get_logger().error("Nao consegui abrir nenhuma camera V4L2 com GStreamer")
            sys.exit(1)

        self.timer = self.create_timer(1.0 / 30.0, self.tick)

    def get_video_devices(self):
        devices = sorted(glob.glob("/dev/video*"))
        if not devices:
            self.get_logger().error("Nenhum device /dev/video* encontrado")
        else:
            self.get_logger().info(f"Devices V4L2 encontrados: {', '.join(devices)}")
        return devices

    def open_camera(self):
        # Tenta primeiro V4L2 diretamente (mais compatível)
        for device_path in self.get_video_devices():
            index = int(device_path.replace("/dev/video", ""))
            self.get_logger().info(f"Tentando V4L2 direto em /dev/video{index}")
            cap = cv2.VideoCapture(index)
            if cap.isOpened():
                # Configura resolução
                cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
                cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 400)
                self.get_logger().info(f"Camera aberta em {device_path} (V4L2)")
                return cap
            cap.release()

        # Fallback: tenta GStreamer
        for device in self.get_video_devices():
            for pipeline in self.build_pipelines(device):
                self.get_logger().info(f"Tentando pipeline GStreamer: {pipeline}")
                cap = cv2.VideoCapture(pipeline, cv2.CAP_GSTREAMER)
                if cap.isOpened():
                    self.get_logger().info(f"Camera aberta em {device} (GStreamer)")
                    return cap
                cap.release()

        return cv2.VideoCapture()

    def build_pipelines(self, device):
        sink = (
            "videoconvert ! videoscale ! "
            "video/x-raw,width=640,height=400,format=BGR ! "
            "appsink drop=true max-buffers=1 sync=false"
        )

        pipelines = []
        for caps, width, height in [("image/jpeg", "640", "480"), ("image/jpeg", "1280", "720")]:
            src = (
                f"v4l2src device={device} io-mode=2 do-timestamp=true ! "
                f"{caps},width={width},height={height},framerate=30/1 ! "
            )
            pipelines.append(src + "jpegdec ! " + sink)

        raw_src = (
            f"v4l2src device={device} io-mode=2 ! "
            "video/x-raw,width=640,height=480,framerate=30/1 ! "
        )
        pipelines.append(raw_src + sink)
        return pipelines

    def tick(self):
        if not rclpy.ok():
            return

        ok, frame = self.cap.read()
        if not ok or frame is None:
            return
        view = frame
        stamp = self.get_clock().now().to_msg()

        msg = self.bridge.cv2_to_imgmsg(view, encoding="bgr8")
        msg.header.stamp = stamp
        msg.header.frame_id = "camera"
        try:
            self.pub_raw.publish(msg)
        except RCLError:
            return

        ok_jpg, buf = cv2.imencode(".jpg", view, [cv2.IMWRITE_JPEG_QUALITY, 85])
        if ok_jpg:
            cmsg = CompressedImage()
            cmsg.header.stamp = stamp
            cmsg.header.frame_id = "camera"
            cmsg.format = "jpeg"
            cmsg.data = buf.tobytes()
            try:
                self.pub_compressed.publish(cmsg)
            except RCLError:
                return

    def destroy_node(self):
        try:
            self.cap.release()
        except KeyboardInterrupt:
            pass
        finally:
            super().destroy_node()


def main():
    rclpy.init()
    node = CameraPublisher()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException, RCLError):
        pass
    finally:
        try:
            node.destroy_node()
        except (KeyboardInterrupt, RCLError):
            pass
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()