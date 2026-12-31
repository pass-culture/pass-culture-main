import{n}from"./rolldown-runtime-Dxh6kD9_.js";import{t}from"./jsx-runtime-CKGfaFLx.js";import{n as e,t as r}from"./Slider-Bs1Or7P8.js";import{a,c,n as o,s}from"./index.esm-Cy_xEQ92.js";var i,l,u,d,f,p;function m(){return(m=n((()=>{a(),e(),i=t(),l={title:`@/ui-kit/forms/Slider`,component:r},u=({children:n})=>{let t=s({defaultValues:{scale:`km`}});return i.jsx(o,{...t,children:i.jsx(`form`,{children:n})})},d={args:{name:`myField`,scale:`km`,onChange:()=>{}},decorators:[n=>i.jsx(`div`,{style:{padding:`2rem`},children:i.jsx(n,{})})]},f={args:{name:`myField`,scale:`km`},decorators:[n=>i.jsx(`div`,{style:{width:300,height:300},children:i.jsx(u,{children:i.jsx(n,{})})})],render:n=>{let{register:t}=c();return i.jsx(r,{...n,...t(`myField`)})}},p=[`Default`,`WithinForm`],d.parameters={...d.parameters,docs:{...d.parameters?.docs,source:{originalSource:`{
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