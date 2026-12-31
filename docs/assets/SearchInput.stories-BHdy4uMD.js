import{n}from"./rolldown-runtime-Dxh6kD9_.js";import{f}from"./iframe-Ba-w7o7Y.js";import{t}from"./jsx-runtime-CKGfaFLx.js";import{n as r,t as i}from"./SearchInput-Cbk01Qzt.js";var a,o,s,c,l,u,d,e,p,m,h,g;function _(){return(_=n((()=>{r(),a=f(),o=t(),s={title:`@/design-system/SearchInput`,component:i},c={args:{label:`Default`}},l={args:{label:`Label`,description:`description`}},u={args:{label:`Disabled`,disabled:!0,value:`test`}},d={args:{label:`Disabled`,error:`This is an error message`}},e={args:{label:`Required`,required:!0}},p={args:{label:`Characters count`,maxCharactersCount:200}},m={args:{label:`Characters count and error`,maxCharactersCount:200,error:`This is an error message`}},h={render:()=>{let[n,f]=a.useState(`default value`);return o.jsx(i,{label:`Controlled`,value:n,onChange:n=>{f(n.target.value)},name:`search`})}},g=[`Default`,`HasDescription`,`IsDisabled`,`HasError`,`IsRequired`,`HasCharactersCount`,`HasCharactersCountAndError`,`Controlled`],c.parameters={...c.parameters,docs:{...c.parameters?.docs,source:{originalSource:`{
  args: {
    label: 'Default'
  }
}`,...c.parameters?.docs?.source}}},l.parameters={...l.parameters,docs:{...l.parameters?.docs,source:{originalSource:`{
  args: {
    label: 'Label',
    description: 'description'
  }
}`,...l.parameters?.docs?.source}}},u.parameters={...u.parameters,docs:{...u.parameters?.docs,source:{originalSource:`{
  args: {
    label: 'Disabled',
    disabled: true,
    value: 'test'
  }
}`,...u.parameters?.docs?.source}}},d.parameters={...d.parameters,docs:{...d.parameters?.docs,source:{originalSource:`{
  args: {
    label: 'Disabled',
    error: 'This is an error message'
  }
}`,...d.parameters?.docs?.source}}},e.parameters={...e.parameters,docs:{...e.parameters?.docs,source:{originalSource:`{
  args: {
    label: 'Required',
    required: true
  }
}`,...e.parameters?.docs?.source}}},p.parameters={...p.parameters,docs:{...p.parameters?.docs,source:{originalSource:`{
  args: {
    label: 'Characters count',
    maxCharactersCount: 200
  }
}`,...p.parameters?.docs?.source}}},m.parameters={...m.parameters,docs:{...m.parameters?.docs,source:{originalSource:`{
  args: {
    label: 'Characters count and error',
    maxCharactersCount: 200,
    error: 'This is an error message'
  }
}`,...m.parameters?.docs?.source}}},h.parameters={...h.parameters,docs:{...h.parameters?.docs,source:{originalSource:`{
  render: () => {
    const [value, setValue] = useState<string>('default value');
    return <SearchInput label='Controlled' value={value} onChange={e => {
      setValue(e.target.value);
    }} name='search' />;
  }
}`,...h.parameters?.docs?.source}}}})))()}_();export{h as Controlled,c as Default,p as HasCharactersCount,m as HasCharactersCountAndError,l as HasDescription,d as HasError,u as IsDisabled,e as IsRequired,g as __namedExportsOrder,s as default};