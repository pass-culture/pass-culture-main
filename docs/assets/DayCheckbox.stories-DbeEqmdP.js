import{a,n}from"./rolldown-runtime-Dxh6kD9_.js";import{f}from"./iframe-DWb6e-f0.js";import{t}from"./jsx-runtime-CKGfaFLx.js";import{t as i}from"./classnames-CNnCuON2.js";import{n as e,t as o}from"./Tooltip-BtxzjssP.js";import{a as u,c,n as l,s}from"./index.esm-Cy_xEQ92.js";var d,r,p,m;function h(){return(h=n((()=>{d=`_checkbox_vfvmr_1`,r=`_disabled_vfvmr_9`,p=`_error_vfvmr_12`,m={checkbox:d,disabled:r,"checkbox-input":`_checkbox-input_vfvmr_9`,error:p,"checkbox-label":`_checkbox-label_vfvmr_22`,"visually-hidden":`_visually-hidden_vfvmr_64`}})))()}var g,_,v,y;function b(){return(b=n((()=>{g=a(i(),1),_=f(),e(),h(),v=t(),y=_.forwardRef(({name:a,className:n,label:f,hasError:t,onChange:i,onBlur:e,checked:u,disabled:c,tooltipContent:l},s)=>{let d=_.useId();return v.jsxs(`div`,{className:(0,g.default)(m.checkbox,{[m.disabled]:c,[m.error]:!!t},n),children:[v.jsxs(`label`,{className:m[`checkbox-label`],htmlFor:d,children:[v.jsx(`span`,{id:`${a}-label`,"aria-hidden":`true`,children:f}),v.jsx(`span`,{className:m[`visually-hidden`],children:l})]}),v.jsx(o,{content:l,children:v.jsx(`input`,{type:`checkbox`,className:m[`checkbox-input`],"aria-labelledby":`${a}-label`,"aria-invalid":t,name:a,ref:s,onChange:i,onBlur:e,checked:u,disabled:c,id:d})})]})}),y.displayName=`DayCheckbox`;try{y.displayName=`DayCheckbox`,y.__docgenInfo={description:``,displayName:`DayCheckbox`,filePath:`/home/runner/work/pass-culture-main/pass-culture-main/pro/src/ui-kit/form/DayCheckbox/DayCheckbox.tsx`,methods:[],props:{name:{defaultValue:null,declarations:[{fileName:`pro/src/ui-kit/form/DayCheckbox/DayCheckbox.tsx`,name:`TypeLiteral`}],description:`Name of the input. Used for identifying it in an uncontrolled form, and for referencing the error`,name:`name`,required:!0,tags:{},type:{name:`string`}},className:{defaultValue:null,declarations:[{fileName:`pro/src/ui-kit/form/DayCheckbox/DayCheckbox.tsx`,name:`TypeLiteral`}],description:``,name:`className`,required:!1,tags:{},type:{name:`string`}},hasError:{defaultValue:null,declarations:[{fileName:`pro/src/ui-kit/form/DayCheckbox/DayCheckbox.tsx`,name:`TypeLiteral`}],description:`Error text for the checkbox`,name:`hasError`,required:!1,tags:{},type:{name:`boolean`}},onChange:{defaultValue:null,declarations:[{fileName:`pro/src/ui-kit/form/DayCheckbox/DayCheckbox.tsx`,name:`TypeLiteral`}],description:``,name:`onChange`,required:!1,tags:{},type:{name:`ChangeEventHandler<HTMLInputElement, HTMLInputElement>`}},onBlur:{defaultValue:null,declarations:[{fileName:`pro/src/ui-kit/form/DayCheckbox/DayCheckbox.tsx`,name:`TypeLiteral`}],description:``,name:`onBlur`,required:!1,tags:{},type:{name:`FocusEventHandler<HTMLInputElement>`}},label:{defaultValue:null,declarations:[{fileName:`pro/src/ui-kit/form/DayCheckbox/DayCheckbox.tsx`,name:`TypeLiteral`}],description:``,name:`label`,required:!0,tags:{},type:{name:`ReactNode`}},checked:{defaultValue:null,declarations:[{fileName:`pro/src/ui-kit/form/DayCheckbox/DayCheckbox.tsx`,name:`TypeLiteral`}],description:``,name:`checked`,required:!1,tags:{},type:{name:`boolean`}},disabled:{defaultValue:null,declarations:[{fileName:`pro/src/ui-kit/form/DayCheckbox/DayCheckbox.tsx`,name:`TypeLiteral`}],description:``,name:`disabled`,required:!1,tags:{},type:{name:`boolean`}},tooltipContent:{defaultValue:null,declarations:[{fileName:`pro/src/ui-kit/form/DayCheckbox/DayCheckbox.tsx`,name:`TypeLiteral`}],description:``,name:`tooltipContent`,required:!0,tags:{},type:{name:`ReactNode`}}},tags:{}}}catch{}})))()}var x,S,C,w,T,E,D,O;function k(){return(k=n((()=>{u(),b(),x=t(),S={title:`@/ui-kit/forms/DayCheckbox`,component:y},C=({children:a})=>{let n=s({defaultValues:{myField:!0}});return x.jsx(l,{...n,children:x.jsx(`form`,{children:a})})},w={args:{label:`L`,tooltipContent:`Lundi`,name:`myField`,checked:!0,onChange:()=>{}}},T={args:{label:`L`,tooltipContent:`Lundi`,name:`myField`,checked:!1,disabled:!0,onChange:()=>{}}},E={args:{label:`L`,tooltipContent:`Lundi`,name:`myField`,checked:!1,hasError:!0,onChange:()=>{}}},D={args:{label:`L`,tooltipContent:`Lundi`},decorators:[a=>x.jsx(C,{children:x.jsx(a,{})})],render:a=>{let{register:n}=c();return x.jsx(y,{...a,...n(`myField`)})}},O=[`Default`,`Disabled`,`WithinAGroupInError`,`WithinForm`],w.parameters={...w.parameters,docs:{...w.parameters?.docs,source:{originalSource:`{
  args: {
    label: 'L',
    tooltipContent: 'Lundi',
    name: 'myField',
    checked: true,
    onChange: () => {
      //  Control the result here with e.target.checked
    }
  }
}`,...w.parameters?.docs?.source}}},T.parameters={...T.parameters,docs:{...T.parameters?.docs,source:{originalSource:`{
  args: {
    label: 'L',
    tooltipContent: 'Lundi',
    name: 'myField',
    checked: false,
    disabled: true,
    onChange: () => {
      //  Control the result here with e.target.checked
    }
  }
}`,...T.parameters?.docs?.source}}},E.parameters={...E.parameters,docs:{...E.parameters?.docs,source:{originalSource:`{
  args: {
    label: 'L',
    tooltipContent: 'Lundi',
    name: 'myField',
    checked: false,
    hasError: true,
    onChange: () => {
      //  Control the result here with e.target.checked
    }
  }
}`,...E.parameters?.docs?.source}}},D.parameters={...D.parameters,docs:{...D.parameters?.docs,source:{originalSource:`{
  args: {
    label: 'L',
    tooltipContent: 'Lundi'
  },
  decorators: [Story => <Wrapper>
        <Story />
      </Wrapper>],
  render: args => {
    const {
      register
    } = useFormContext<{
      myField: boolean;
    }>();
    return <DayCheckbox {...args} {...register('myField')} />;
  }
}`,...D.parameters?.docs?.source}}}})))()}k();export{w as Default,T as Disabled,E as WithinAGroupInError,D as WithinForm,O as __namedExportsOrder,S as default};