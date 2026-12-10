import{n as e}from"./rolldown-runtime-Dxh6kD9_.js";import{t}from"./jsx-runtime-DclU3Yl9.js";import{n,t as r}from"./Slider-CxqqLXkg.js";import{a as i,c as a,n as o,s}from"./index.esm-CELPx7U3.js";var c,l,u,d,f,p;function m(){return(m=e((()=>{i(),n(),c=t(),l={title:`@/ui-kit/forms/Slider`,component:r},u=({children:e})=>{let t=s({defaultValues:{scale:`km`}});return(0,c.jsx)(o,{...t,children:(0,c.jsx)(`form`,{children:e})})},d={args:{name:`myField`,scale:`km`,onChange:()=>{}},decorators:[e=>(0,c.jsx)(`div`,{style:{padding:`2rem`},children:(0,c.jsx)(e,{})})]},f={args:{name:`myField`,scale:`km`},decorators:[e=>(0,c.jsx)(`div`,{style:{width:300,height:300},children:(0,c.jsx)(u,{children:(0,c.jsx)(e,{})})})],render:e=>{let{register:t}=a();return(0,c.jsx)(r,{...e,...t(`myField`)})}},p=[`Default`,`WithinForm`],d.parameters={...d.parameters,docs:{...d.parameters?.docs,source:{originalSource:`{
  args: {
    name: 'myField',
    scale: 'km',
    onChange: () => {
      //  Control the result here with e.target.value
    }
  },
  decorators: [Story => {
    return <div style={{
      padding: '2rem'
    }}>
          <Story />
        </div>;
  }]
}`,...d.parameters?.docs?.source}}},f.parameters={...f.parameters,docs:{...f.parameters?.docs,source:{originalSource:`{
  args: {
    name: 'myField',
    scale: 'km'
  },
  decorators: [Story => <div style={{
    width: 300,
    height: 300
  }}>
        <Wrapper>
          <Story />
        </Wrapper>
      </div>],
  render: args => {
    const {
      register
    } = useFormContext<{
      myField: number;
    }>();
    return <Slider {...args} {...register('myField')} />;
  }
}`,...f.parameters?.docs?.source}}}})))()}m();export{d as Default,f as WithinForm,p as __namedExportsOrder,l as default};