#version 330 core
invariant gl_Position;
layout (location = 0) in vec3 position;
layout (location = 1) in vec3 color;
layout (location = 2) in vec3 normal;
layout (location = 3) in uint edge_surface_index;
uniform mat4 transform;
uniform float point_size;
out vec3 world_position;
out vec3 object_color;
out vec3 world_normal;
flat out uint edge_surface_offset;
void main() {
    world_position = position;
    object_color = color;
    world_normal = normal;
    gl_PointSize = point_size;
    gl_Position = transform * vec4(position, 1.0);
    edge_surface_offset = edge_surface_index;
}
