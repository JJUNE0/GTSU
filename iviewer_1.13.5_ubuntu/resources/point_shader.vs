#version 330 core
layout (location = 0) in vec3 aPos;

out vec2 TexCoords;
flat out int isVisible;

uniform mat4 viewProjection;
uniform mat4 modelMat;
uniform float max_height;
uniform float min_height;

void main()
{
    isVisible = 1;
    if (aPos == vec3(0.0)) isVisible = 0;
    vec4 model_Position = modelMat * vec4(aPos, 1.0);
    float tex_y = (model_Position.y - min_height)/(max_height-min_height+0.00000001);
    tex_y = min(1.0, max(0.0, tex_y));
    TexCoords = vec2(0.5, tex_y);    
    gl_Position = viewProjection * model_Position;
}