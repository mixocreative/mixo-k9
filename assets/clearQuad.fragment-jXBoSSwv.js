import{lt as e}from"./scene-RoGSSKDE.js";var t=`clearQuadPixelShader`,n=`uniform color: vec4f;@fragment
fn main(input: FragmentInputs)->FragmentOutputs {fragmentOutputs.color=uniforms.color;}
`;e.ShadersStoreWGSL[t]||(e.ShadersStoreWGSL[t]=n);var r={name:t,shader:n};export{r as clearQuadPixelShaderWGSL};