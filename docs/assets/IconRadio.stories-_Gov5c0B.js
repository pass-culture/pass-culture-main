import{n}from"./rolldown-runtime-Dxh6kD9_.js";import{t}from"./jsx-runtime-CKGfaFLx.js";import{a,c,n as i,s}from"./index.esm-Dx2kH1Iy.js";import{n as o,t as e}from"./IconRadio-CQ38_363.js";var r,l,u,d,f,p;function m(){return(m=n((()=>{a(),o(),r=t(),l={title:`@/ui-kit/forms/IconRadio`,component:e},u=({children:n})=>{let t=s({defaultValues:{myField:!0}});return r.jsx(i,{...t,children:r.jsx(`form`,{children:n})})},d={args:{label:`Radio input`,name:`myField`,icon:`A`,checked:!1,onChange:()=>{}},decorators:[n=>r.jsx(`div`,{style:{padding:`2rem`},children:r.jsx(n,{})})]},f={args:{label:`Radio input`,name:`myField`,icon:`B`},decorators:[n=>r.jsx(`div`,{style:{padding:`2rem`},children:r.jsx(u,{children:r.jsx(n,{})})})],render:n=>{let{register:t}=c();return r.jsx(e,{...n,...t(`myField`)})}},p=[`Default`,`WithinForm`],d.parameters={...d.parameters,docs:{...d.parameters?.docs,source:{originalSource:`{
  args: {
    label: 'Radio input',
    name: 'myField',
    icon: 'A',
    checked: false,
    onChange: () => {
      //  Control the result here with e.target.checked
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
    label: 'Radio input',
    name: 'myField',
    icon: 'B'
  },
  decorators: [Story => <div style={{
    padding: '2rem'
  }}>
        <Wrapper>
          <Story />
        </Wrapper>
      </div>],
  render: args => {
    const {
      register
    } = useFormContext<{
      myField: boolean;
    }>();
    return <IconRadio {...args} {...register('myField')} />;
  }
}`,...f.parameters?.docs?.source}}}})))()}m();export{d as Default,f as WithinForm,p as __namedExportsOrder,l as default};