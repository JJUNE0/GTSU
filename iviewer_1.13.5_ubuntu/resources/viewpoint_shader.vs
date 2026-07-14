#version 330 core
layout (location = 0) in vec3 aPos;

uniform mat4 viewProjection;
uniform mat4 modelMat;

void main()
{
    gl_Position = viewProjection * modelMat * vec4(aPos, 1.0);
}