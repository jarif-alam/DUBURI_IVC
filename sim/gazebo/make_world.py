#!/usr/bin/env python3
"""Writes pool.sdf: a 50 x 25 x 3 m pool, the DUBURI speaker (exciter in its mug) on a stand in one corner, and a
bot that carries the waterproof CCTV microphone. Gazebo Harmonic. x along the pool, z = 0 is the water surface."""
import math, os
RTF = float(os.environ.get("RTF", "1"))
L, W, D = 50.0, 25.0, 3.0
SPEAKER = (1.2, 1.2, -1.5)              # sender: stands in the corner, looks into the pool
HEAD = math.radians(26)                 # and in this direction: the opposite corner. The bot drives away along this line
MIC = (-0.30, 0.0, -0.08)               # receiver: place of the microphone on the bot (tail, looks back at the speaker)
DEPTH = -1.5
CURRENT = (0.05, 0.04)                  # m/s: slow water, so the bot has to work to stay where it is
at = lambda d: (SPEAKER[0] + d * math.cos(HEAD), SPEAKER[1] + d * math.sin(HEAD))
START = (*at(2), DEPTH)
# thruster: name, place, roll and pitch (it pushes along its own z axis)
WIDE = (25.0, -12.0, 20.0), 0.78, 1.66    # the overview camera: place, tilt, angle of view
THR = [("port", "0 0.22 0", "0 1.5708 0"), ("starboard", "0 -0.22 0", "0 1.5708 0"), ("vertical", "0 0 0.10", "0 0 0"), ("lateral", "0.16 0 -0.08", "-1.5708 0 0")]


def box(name, pose, size, rgba, collide=True, yaw=0):
    g = f'<geometry><box><size>{size[0]} {size[1]} {size[2]}</size></box></geometry>'
    m = f'<material><ambient>{rgba}</ambient><diffuse>{rgba}</diffuse><specular>0.1 0.1 0.1 1</specular></material>'
    return (f'<visual name="{name}"><pose>{" ".join(map(str, pose))} 0 0 {yaw}</pose>{g}{m}</visual>'
            + (f'<collision name="{name}_c"><pose>{" ".join(map(str, pose))} 0 0 {yaw}</pose>{g}</collision>' if collide else ""))


def cyl(name, pose, r, h, rgba):
    return (f'<visual name="{name}"><pose>{pose}</pose><geometry><cylinder><radius>{r}</radius><length>{h}</length></cylinder></geometry>'
            f'<material><ambient>{rgba}</ambient><diffuse>{rgba}</diffuse><specular>0.3 0.3 0.3 1</specular></material></visual>')


def camera(name, topic, pose, fov):
    return (f'<sensor name="{name}" type="camera"><pose>{pose}</pose><topic>{topic}</topic><update_rate>2</update_rate><always_on>1</always_on>'
            f'<camera><horizontal_fov>{fov}</horizontal_fov><image><width>960</width><height>540</height><format>R8G8B8</format></image><clip><near>0.05</near><far>120</far></clip></camera></sensor>')


tile, line = "0.55 0.80 0.88 1", "0.10 0.25 0.45 1"
pool = box("floor", (L / 2, W / 2, -D - .05), (L, W, .1), tile)
pool += box("w1", (-.1, W / 2, -D / 2), (.2, W, D + .3), tile) + box("w2", (L + .1, W / 2, -D / 2), (.2, W, D + .3), tile)
pool += box("w3", (L / 2, W + .1, -D / 2), (L, .2, D + .3), tile)     # no wall on the camera's side: it would hide the speaker
for i in range(1, 8):
    pool += box(f"lane{i}", (L / 2, W * i / 8, -D + .006), (L - 4, .25, .01), line, collide=False)
for d in (5, 10, 20, 30, 40, 50):       # range marks on the floor, measured from the speaker
    pool += box(f"mark{d}", (*at(d), -D + .012), (.35, 5 if d < 50 else 2.5, .012), "0.95 0.65 0.10 1", collide=False, yaw=HEAD)

# --- ROV: 12 kg, floats level: its hull pushes away exactly its own weight of water
hx, hy, hz = .40, .30, .10
rov = f'''<model name="rov"><pose>{START[0]} {START[1]} {START[2]} 0 0 {HEAD}</pose>
<link name="base"><inertial><pose>0 0 -0.03 0 0 0</pose><mass>11.896</mass><inertia><ixx>0.12</ixx><iyy>0.20</iyy><izz>0.27</izz></inertia></inertial>
{box("hull", (0, 0, .04), (hx, hy, hz), "0.95 0.75 0.05 1")}
{cyl("tube", "0 0 -0.08 0 1.5708 0", .06, .42, "0.12 0.13 0.16 1")}
{box("skidl", (0, .13, -.17), (.42, .02, .02), "0.12 0.13 0.16 1", False)}{box("skidr", (0, -.13, -.17), (.42, .02, .02), "0.12 0.13 0.16 1", False)}
{cyl("mic", "-0.27 0 -0.08 0 1.5708 0", .024, .08, "0.88 0.89 0.91 1")}{cyl("grille", "-0.313 0 -0.08 0 1.5708 0", .019, .008, "0.85 0.15 0.12 1")}
{camera("chase", "chase", "-1.25 0.75 0.42 0 0.30 -0.56", 0.95)}</link>
'''
for n, xyz, rpy in THR:
    rov += f'''<link name="{n}"><pose>{xyz} {rpy}</pose><inertial><mass>0.02</mass><inertia><ixx>2e-5</ixx><iyy>2e-5</iyy><izz>4e-5</izz></inertia></inertial>
{cyl("duct", "0 0 0 0 0 0", .05, .07, "0.12 0.13 0.16 1")}<visual name="blade"><geometry><box><size>0.085 0.018 0.012</size></box></geometry><material><ambient>0.9 0.2 0.15 1</ambient><diffuse>0.9 0.2 0.15 1</diffuse></material></visual></link>
<joint name="{n}_joint" type="revolute"><parent>base</parent><child>{n}</child><axis><xyz>0 0 1</xyz><limit><lower>-1e12</lower><upper>1e12</upper><effort>1e6</effort></limit></axis></joint>
<plugin filename="gz-sim-thruster-system" name="gz::sim::systems::Thruster"><namespace>rov</namespace><joint_name>{n}_joint</joint_name>
<thrust_coefficient>0.10</thrust_coefficient><fluid_density>998</fluid_density><propeller_diameter>0.076</propeller_diameter><max_thrust_cmd>20</max_thrust_cmd><min_thrust_cmd>-20</min_thrust_cmd><velocity_control>true</velocity_control></plugin>
'''
rov += '''<plugin filename="gz-sim-hydrodynamics-system" name="gz::sim::systems::Hydrodynamics"><link_name>base</link_name><default_current>CURRENT</default_current>
<xDotU>-5</xDotU><yDotV>-9</yDotV><zDotW>-11</zDotW><kDotP>-0.08</kDotP><mDotQ>-0.12</mDotQ><nDotR>-0.12</nDotR>
<xU>-6</xU><xUabsU>-25</xUabsU><yV>-9</yV><yVabsV>-60</yVabsV><zW>-12</zW><zWabsW>-80</zWabsW>
<kP>-0.6</kP><kPabsP>-1.0</kPabsP><mQ>-0.8</mQ><mQabsQ>-1.2</mQabsQ><nR>-0.9</nR><nRabsR>-1.2</nRabsR></plugin>
<plugin filename="gz-sim-odometry-publisher-system" name="gz::sim::systems::OdometryPublisher"><odom_frame>world</odom_frame><robot_base_frame>rov/base</robot_base_frame><odom_publish_frequency>50</odom_publish_frequency><dimensions>3</dimensions></plugin></model>
'''.replace("CURRENT", f"{CURRENT[0]} {CURRENT[1]} 0")
x, y, z = SPEAKER
rx = f'''<model name="speaker"><static>true</static><pose>{x} {y} 0 0 0 {HEAD}</pose><link name="base">
{box("foot", (0, 0, -D + .03), (.5, .5, .06), "0.35 0.35 0.38 1", False)}{cyl("pole", f"0 0 {(z - D) / 2} 0 0 0", .015, D + z, "0.75 0.75 0.78 1")}
{cyl("mug", f"0.05 0 {z} 0 1.5708 0", .045, .067, "0.20 0.50 0.80 1")}{cyl("mug_lid", f"0.01 0 {z} 0 1.5708 0", .053, .022, "0.95 0.55 0.10 1")}
{cyl("cable", f"-0.01 0 {z / 2} 0 0 0", .005, -z, "0.05 0.05 0.05 1")}</link></model>'''
cams = f'''<model name="cameras"><static>true</static><link name="l">{camera("wide", "wide", " ".join(map(str, WIDE[0])) + f" 0 {WIDE[1]} 1.5708", WIDE[2])}{camera("speakercam", "speakercam", f"{x - .75} {y - .75} {z + .42} 0 0.22 0.62", 1.0)}</link></model>'''
# the live window: a view over the pool, and two small pictures from the cameras
def panel(kind, name, title, x, y, w, h, inside=""):
    return (f'<plugin filename="{kind}" name="{name}"><gz-gui><title>{title}</title><property type="bool" key="showTitleBar">{"true" if title else "false"}</property><property type="string" key="state">floating</property>'
            f'<property type="double" key="x">{x}</property><property type="double" key="y">{y}</property><property type="double" key="width">{w}</property><property type="double" key="height">{h}</property></gz-gui>{inside}</plugin>')


hidden = lambda kind, name: panel(kind, name, "", 0, 0, 5, 5)
gui = f'''<gui fullscreen="0"><plugin filename="MinimalScene" name="3D View"><gz-gui><title>Pool</title><property type="bool" key="showTitleBar">false</property><property type="string" key="state">docked</property></gz-gui>
<engine>ogre2</engine><scene>scene</scene><ambient_light>0.45 0.60 0.68</ambient_light><background_color>0.62 0.82 0.92</background_color><camera_pose>8 -9 9 0 0.52 1.15</camera_pose></plugin>
{hidden("EntityContextMenuPlugin", "Entity context menu")}{hidden("GzSceneManager", "Scene Manager")}{hidden("InteractiveViewControl", "Interactive view control")}{hidden("CameraTracking", "Camera Tracking")}
{panel("WorldStats", "World stats", "", 10, 10, 290, 110, "<sim_time>true</sim_time><real_time_factor>true</real_time_factor><topic>/world/pool/stats</topic>")}
{panel("ImageDisplay", "Chase", "Bot with the microphone", 10, 130, 380, 250, "<topic>chase</topic><topic_picker>false</topic_picker>")}{panel("ImageDisplay", "Mic", "Behind the speaker", 10, 390, 380, 250, "<topic>speakercam</topic><topic_picker>false</topic_picker>")}</gui>'''
world = f'''<?xml version="1.0"?>
<!-- made by make_world.py -->
<sdf version="1.9"><world name="pool"><physics name="p" type="dart"><max_step_size>0.004</max_step_size><real_time_factor>{RTF}</real_time_factor></physics>
<gravity>0 0 -9.81</gravity>{gui}
<plugin filename="gz-sim-physics-system" name="gz::sim::systems::Physics"/><plugin filename="gz-sim-user-commands-system" name="gz::sim::systems::UserCommands"/>
<plugin filename="gz-sim-scene-broadcaster-system" name="gz::sim::systems::SceneBroadcaster"/>
<plugin filename="gz-sim-sensors-system" name="gz::sim::systems::Sensors"><render_engine>ogre2</render_engine></plugin>
<plugin filename="gz-sim-buoyancy-system" name="gz::sim::systems::Buoyancy"><graded_buoyancy><default_density>998</default_density><density_change><above_depth>0</above_depth><density>1.2</density></density_change></graded_buoyancy></plugin>
<scene><ambient>0.45 0.60 0.68 1</ambient><background>0.62 0.82 0.92 1</background><shadows>true</shadows></scene>
<light type="directional" name="sun"><cast_shadows>true</cast_shadows><pose>25 12 20 0 0 0</pose><diffuse>0.85 0.88 0.85 1</diffuse><specular>0.2 0.2 0.2 1</specular><direction>0.3 0.25 -0.9</direction></light>
<model name="water"><static>true</static><link name="l"><visual name="surface"><cast_shadows>false</cast_shadows><transparency>0.75</transparency><pose>{L / 2} {W / 2} 0 0 0 0</pose><geometry><box><size>{L} {W} 0.01</size></box></geometry>
<material><ambient>0.05 0.35 0.60 1</ambient><diffuse>0.10 0.45 0.70 1</diffuse><specular>0.6 0.6 0.6 1</specular></material></visual></link></model>
<model name="pool"><static>true</static><link name="l">{pool}</link></model>
{rov}{rx}{cams}</world></sdf>'''
if __name__ == "__main__":
    open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "pool.sdf"), "w").write(world)
    print("pool.sdf written")
