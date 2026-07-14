#version 330 core

layout (location = 0) in	vec3	vertexMC;
layout (location = 3) in	vec2	tcoordMC;

out	vec2	tcoordVC;

void main()
{
	tcoordVC = tcoordMC;
	gl_Position = vec4(vertexMC, 1.0f);
}
