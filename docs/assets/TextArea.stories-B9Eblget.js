import{n}from"./rolldown-runtime-Dxh6kD9_.js";import{t}from"./jsx-runtime-CKGfaFLx.js";import{n as e,t as r}from"./TextArea-JXwKLyfl.js";import{a,c,n as o,s}from"./index.esm-DvVPXp8Q.js";var i,l,u,d,f,p,m,h,g,_;function v(){return(v=n((()=>{a(),e(),i=t(),l=({children:n})=>{let t=s({defaultValues:{myField:`default value`}});return i.jsx(o,{...t,children:i.jsx(`form`,{children:n})})},u={title:`@/ui-kit/forms/TextArea`,component:r},d={args:{name:`description`,label:`Description`,required:!0}},f={args:{name:`description`,label:`Description`,error:`This is an error`}},p={args:{name:`description`,label:`Description`,initialRows:20}},m={args:{name:`description`,label:`Description`,disabled:!0}},h={args:{name:`description`,label:`Description`,hasTemplateButton:!0,wordingTemplate:`Template content...`,onPressTemplateButton:()=>{}}},g={args:{name:`description`,label:`Description`},decorators:[n=>i.jsx(l,{children:i.jsx(n,{})})],render:n=>{let{setValue:t,watch:e}=c();return i.jsx(r,{...n,value:e(`myField`),onChange:n=>{t(`myField`,n.target.value)}})}},_=[`Default`,`WithError`,`WithInitialHeight`,`Disabled`,`WithGeneratedTemplate`,`WithinForm`],d.parameters={...d.parameters,docs:{...d.parameters?.docs,source:{originalSource:`{
  args: {
    name: 'description',
    label: 'Description',
    required: true
  }
}`,...d.parameters?.docs?.source}}},f.parameters={...f.parameters,docs:{...f.parameters?.docs,source:{originalSource:`{
  args: {
    name: 'description',
    label: 'Description',
    error: 'This is an error'
  }
}`,...f.parameters?.docs?.source}}},p.parameters={...p.parameters,docs:{...p.parameters?.docs,source:{originalSource:`{
  args: {
    name: 'description',
    label: 'Description',
    initialRows: 20
  }
}`,...p.parameters?.docs?.source}}},m.parameters={...m.parameters,docs:{...m.parameters?.docs,source:{originalSource:`{
  args: {
    name: 'description',
    label: 'Description',
    disabled: true
  }
}`,...m.parameters?.docs?.source}}},h.parameters={...h.parameters,docs:{...h.parameters?.docs,source:{originalSource:`{
  args: {
    name: 'description',
    label: 'Description',
    hasTemplateButton: true,
    wordingTemplate: 'Template content...',
    onPressTemplateButton: () => {}
  }
}`,...h.parameters?.docs?.source}}},g.parameters={...g.parameters,docs:{...g.parameters?.docs,source:{originalSource:`{
  args: {
    name: 'description',
    label: 'Description'
  },
  decorators: [(Story: any) => <Wrapper>
        <Story />
      </Wrapper>],
  render: (args: any) => {
    const {
      setValue,
      watch
    } = useFormContext<{
      myField: string;
    }>();
    return <TextArea {...args} value={watch('myField')} onChange={e => {
      setValue('myField', e.target.value);
    }}></TextArea>;
  }
}`,...g.parameters?.docs?.source}}}})))()}v();export{d as Default,m as Disabled,f as WithError,h as WithGeneratedTemplate,p as WithInitialHeight,g as WithinForm,_ as __namedExportsOrder,u as default};