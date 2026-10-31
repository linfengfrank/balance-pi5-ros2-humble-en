"""Simple UWB position correction for existing odom_combined->base_footprint.
Assumes UWB X/Y have been calibrated into map coordinates. Odometry supplies yaw.
This is NOT a full EKF: it cannot correct heading drift.
"""
import math
import rclpy
from rclpy.node import Node
from rclpy.time import Time
from geometry_msgs.msg import TransformStamped, PoseWithCovarianceStamped
from nav_msgs.msg import Odometry
from tf2_ros import TransformBroadcaster
from nlink_parser2.msg import LinktrackNodeframe2

def yaw_of(q):
    return math.atan2(2*(q.w*q.z+q.x*q.y),1-2*(q.y*q.y+q.z*q.z))

class UWBLocalizer(Node):
    def __init__(self):
        super().__init__('uwb_localizer')
        for k,v in {'uwb_topic':'/nlink_linktrack_nodeframe2','odom_topic':'/odom',
                    'map_frame':'map','odom_frame':'odom_combined','base_frame':'base_footprint',
                    'tag_x':0.0,'tag_y':0.0,'map_x_offset':0.0,'map_y_offset':0.0,
                    'map_yaw_offset':0.0,'max_eop':1.0,'alpha':0.15,
                    'max_position_jump':0.75,'max_age_sec':0.6,'reject_default':True,
                    'position_std':0.25}.items(): self.declare_parameter(k,v)
        self.cfg={k:self.get_parameter(k).value for k in ['uwb_topic','odom_topic','map_frame','odom_frame','base_frame','tag_x','tag_y','map_x_offset','map_y_offset','map_yaw_offset','max_eop','alpha','max_position_jump','max_age_sec','reject_default','position_std']}
        self.last_odom=None;self.last_uwb=None;self.tx=None;self.ty=None
        self.br=TransformBroadcaster(self)
        self.pub=self.create_publisher(PoseWithCovarianceStamped,'/uwb/pose_map',10)
        self.create_subscription(Odometry,self.on_odom,self.cfg['odom_topic'],20)
        self.create_subscription(LinktrackNodeframe2,self.on_uwb,self.cfg['uwb_topic'],20)
        self.create_timer(0.05,self.publish_tf)
        self.get_logger().info('UWB localizer: map->odom_combined, odom yaw unchanged. Ensure no AMCL/SLAM TF publisher!')
    def on_odom(self,m):
        if m.header.frame_id != self.cfg['odom_frame'] or m.child_frame_id != self.cfg['base_frame']:
            self.get_logger().warn('Odometry frame mismatch: '+m.header.frame_id+' -> '+m.child_frame_id,throttle_duration_sec=5.0)
            return
        self.last_odom=m
    def on_uwb(self,m):
        if self.last_odom is None: return
        try: x,y=[float(v) for v in m.pos_3d[:2]]; ex,ey=[float(v) for v in m.eop_3d[:2]]
        except (TypeError,ValueError,IndexError): return
        if not all(math.isfinite(v) for v in [x,y,ex,ey]): return
        if self.cfg['reject_default'] and len(m.pos_3d)>2 and all(abs(float(v)-1.0)<1e-5 for v in m.pos_3d[:3]): return
        if max(ex,ey)>self.cfg['max_eop']: return
        # UWB-to-map calibration (fixed rigid 2D transform)
        a=self.cfg['map_yaw_offset'];c=math.cos(a);s=math.sin(a)
        mx=c*x-s*y+self.cfg['map_x_offset'];my=s*x+c*y+self.cfg['map_y_offset']
        o=self.last_odom.pose.pose;yaw=yaw_of(o.orientation);cy=math.cos(yaw);sy=math.sin(yaw)
        # tag location to base location; assumes heading axes aligned after calibration
        bx=mx-(cy*self.cfg['tag_x']-sy*self.cfg['tag_y'])
        by=my-(sy*self.cfg['tag_x']+cy*self.cfg['tag_y'])
        # map->odom translation such that mapped odom robot pose equals UWB base pose
        ox=o.position.x;oy=o.position.y
        target_x=bx-ox;target_y=by-oy
        if self.tx is not None and math.hypot(target_x-self.tx,target_y-self.ty)>self.cfg['max_position_jump']:
            self.get_logger().warn('UWB jump rejected',throttle_duration_sec=2.0);return
        a=max(0.0,min(1.0,self.cfg['alpha']))
        self.tx=target_x if self.tx is None else (1-a)*self.tx+a*target_x
        self.ty=target_y if self.ty is None else (1-a)*self.ty+a*target_y
        self.last_uwb=self.get_clock().now()
        out=PoseWithCovarianceStamped();out.header.stamp=self.last_uwb.to_msg();out.header.frame_id=self.cfg['map_frame']
        out.pose.pose.position.x=bx;out.pose.pose.position.y=by;out.pose.pose.orientation=o.orientation
        out.pose.covariance[0]=out.pose.covariance[7]=self.cfg['position_std']**2
        out.pose.covariance[14]=1e6;out.pose.covariance[21]=1e6;out.pose.covariance[28]=1e6;out.pose.covariance[35]=1e6
        self.pub.publish(out)
    def publish_tf(self):
        if self.last_uwb is None or self.last_odom is None: return
        if (self.get_clock().now()-self.last_uwb).nanoseconds/1e9>self.cfg['max_age_sec']:
            self.get_logger().warn('UWB stale: global TF paused',throttle_duration_sec=3.0);return
        t=TransformStamped();t.header.stamp=self.get_clock().now().to_msg()
        t.header.frame_id=self.cfg['map_frame'];t.child_frame_id=self.cfg['odom_frame']
        t.transform.translation.x=self.tx;t.transform.translation.y=self.ty;t.transform.rotation.w=1.0
        self.br.sendTransform(t)

def main():
    rclpy.init();n=UWBLocalizer()
    try:rclpy.spin(n)
    except KeyboardInterrupt:pass
    finally:n.destroy_node();rclpy.shutdown()
if __name__=='__main__':main()
