import{a,n}from"./rolldown-runtime-Dxh6kD9_.js";import{f}from"./iframe-DWb6e-f0.js";import{t}from"./jsx-runtime-CKGfaFLx.js";import{n as i,t as e}from"./TextInput-WYACu9zm.js";import{n as o,t as d}from"./Checkbox-DiE9v7B3.js";import{a as l,c,n as u,s}from"./index.esm-Cy_xEQ92.js";var r,p,m;function h(){return(h=n((()=>{r=a(f(),1),o(),i(),p=t(),m=r.forwardRef(({name:a,label:n,disabled:f,requiredIndicator:t=`symbol`,required:i=!0,error:o,max:l,description:c,currency:u=`EUR`,value:s,showFreeCheckbox:m,onChange:h,onBlur:g},_)=>{let v=r.useRef(null),y=`${a}.free`,[b,x]=r.useState(!1),S=!b&&(s===0||s===`0`),C=u===`XPF`?1:.01,w=u===`XPF`?`(en F)`:`(en €)`,T=p.jsx(d,{ref:v,label:`Gratuit`,checked:S,name:y,onChange:n=>{let f=n.target.checked?0:``;h?.({...n,target:{...n.target,name:a,value:f}})},disabled:f});return p.jsx(e,{ref:_,name:a,disabled:f||S&&m,label:`${n} ${w}`,error:o,step:C,min:0,max:l,type:`number`,required:i,description:c,requiredIndicator:t,autoComplete:`off`,onChange:h,onBlur:a=>{x(!1),g?.(a)},onFocus:()=>x(!0),onKeyDown:a=>{C===1&&/[,.]/.test(a.key)&&a.preventDefault()},...m?{extension:T}:{}},String(S))});try{m.displayName=`PriceInput`,m.__docgenInfo={description:`The PriceInput component is a combination of a TextInput and a Checkbox to define prices.
It integrates with Formik for form state management and is used when an null price is meant to be interpreted as free.

---`,displayName:`PriceInput`,filePath:`/home/runner/work/pass-culture-main/pass-culture-main/pro/src/ui-kit/form/PriceInput/PriceInput.tsx`,methods:[],props:{description:{defaultValue:null,declarations:[{fileName:`pro/src/design-system/TextInput/TextInput.tsx`,name:`TypeLiteral`},{fileName:`pro/src/ui-kit/form/PriceInput/PriceInput.tsx`,name:`TypeLiteral`}],description:``,name:`description`,required:!1,tags:{},type:{name:`string`}},disabled:{defaultValue:null,declarations:[{fileName:`pro/src/design-system/TextInput/TextInput.tsx`,name:`TypeLiteral`}],description:``,name:`disabled`,required:!1,tags:{},type:{name:`boolean`}},name:{defaultValue:null,declarations:[{fileName:`pro/src/design-system/TextInput/TextInput.tsx`,name:`TypeLiteral`},{fileName:`pro/src/ui-kit/form/PriceInput/PriceInput.tsx`,name:`TypeLiteral`}],description:`The name of the input, mind what's being used in the form.`,name:`name`,required:!1,tags:{},type:{name:`string`}},required:{defaultValue:{value:`true`},declarations:[{fileName:`pro/src/design-system/TextInput/TextInput.tsx`,name:`TypeLiteral`}],description:``,name:`required`,required:!1,tags:{},type:{name:`boolean`}},max:{defaultValue:null,declarations:[{fileName:`pro/src/design-system/TextInput/TextInput.tsx`,name:`TypeLiteral`}],description:``,name:`max`,required:!1,tags:{},type:{name:`string | number`}},label:{defaultValue:null,declarations:[{fileName:`pro/src/ui-kit/form/PriceInput/PriceInput.tsx`,name:`TypeLiteral`}],description:`A label for the input,
also used as the aria-label for the group.`,name:`label`,required:!0,tags:{},type:{name:`string`}},onChange:{defaultValue:null,declarations:[{fileName:`pro/src/ui-kit/form/PriceInput/PriceInput.tsx`,name:`TypeLiteral`}],description:`A callback when the quantity changes.`,name:`onChange`,required:!1,tags:{},type:{name:`ChangeEventHandler<HTMLInputElement, HTMLInputElement>`}},onBlur:{defaultValue:null,declarations:[{fileName:`pro/src/ui-kit/form/PriceInput/PriceInput.tsx`,name:`TypeLiteral`}],description:`A callback when the quantity text input is blurred.`,name:`onBlur`,required:!1,tags:{},type:{name:`FocusEventHandler<HTMLInputElement>`}},value:{defaultValue:null,declarations:[{fileName:`pro/src/ui-kit/form/PriceInput/PriceInput.tsx`,name:`TypeLiteral`}],description:"The quantity value. Should be `undefined` if the quantity is unlimited.",name:`value`,required:!1,tags:{},type:{name:`string | number | null`}},showFreeCheckbox:{defaultValue:null,declarations:[{fileName:`pro/src/ui-kit/form/PriceInput/PriceInput.tsx`,name:`TypeLiteral`}],description:`A flag to show the "Gratuit" checkbox.`,name:`showFreeCheckbox`,required:!1,tags:{},type:{name:`boolean`}},requiredIndicator:{defaultValue:{value:`symbol`},declarations:[{fileName:`pro/src/ui-kit/form/PriceInput/PriceInput.tsx`,name:`TypeLiteral`}],description:`What type of required indicator is displayed`,name:`requiredIndicator`,required:!1,tags:{},type:{name:`enum`,raw:`RequiredIndicator`,value:[{value:`"symbol"`},{value:`"explicit"`},{value:`"hidden"`}]}},error:{defaultValue:null,declarations:[{fileName:`pro/src/ui-kit/form/PriceInput/PriceInput.tsx`,name:`TypeLiteral`}],description:`A custom error message to be displayed.
If this prop is provided, the error message will be displayed and the field will be marked as errored`,name:`error`,required:!1,tags:{},type:{name:`string`}},currency:{defaultValue:{value:`EUR`},declarations:[{fileName:`pro/src/ui-kit/form/PriceInput/PriceInput.tsx`,name:`TypeLiteral`}],description:`Currency to use to display currency icon`,name:`currency`,required:!1,tags:{default:`EUR`},type:{name:`enum`,raw:`Currency`,value:[{value:`"EUR"`},{value:`"XPF"`}]}}},tags:{param:`props - The props for the PriceInput component.`,returns:`The rendered PriceInput component.`,example:`<PriceInput
 label="Price"
 name="price"
 max={100}
/>`}}}catch{}})))()}var g,_,v,y,b,x,S;function C(){return(C=n((()=>{h(),l(),g=t(),_=({children:a})=>{let n=s({defaultValues:{price:100}});return g.jsx(u,{...n,children:g.jsx(`form`,{children:a})})},v={title:`@/ui-kit/forms/PriceInput`,component:m},y={args:{name:`price`,label:`Prix`}},b={args:{name:`price`,label:`Prix`,showFreeCheckbox:!0}},x={args:{name:`price`,label:`Prix`,currency:`EUR`},decorators:[a=>g.jsx(_,{children:g.jsx(a,{})})],render:a=>{let{setValue:n,watch:f}=c();return g.jsx(m,{...a,value:f(`price`),onChange:a=>{n(`price`,a.target.value?Number(a.target.value):void 0)}})}},S=[`Default`,`WithCheckbox`,`WithinForm`],y.parameters={...y.parameters,docs:{...y.parameters?.docs,source:{originalSource:`{
  args: {
    name: 'price',
    label: 'Prix'
  }
}`,...y.parameters?.docs?.source}}},b.parameters={...b.parameters,docs:{...b.parameters?.docs,source:{originalSource:`{
  args: {
    name: 'price',
    label: 'Prix',
    showFreeCheckbox: true
  }
}`,...b.parameters?.docs?.source}}},x.parameters={...x.parameters,docs:{...x.parameters?.docs,source:{originalSource:`{
  args: {
    name: 'price',
    label: 'Prix',
    currency: 'EUR'
  },
  decorators: [(Story: any) => <Wrapper>
        <Story />
      </Wrapper>],
  render: (args: any) => {
    const {
      setValue,
      watch
    } = useFormContext<{
      price?: number;
    }>();
    return <PriceInput {...args} value={watch('price')} onChange={e => {
      setValue('price', e.target.value ? Number(e.target.value) : undefined);
    }} />;
  }
}`,...x.parameters?.docs?.source}}}})))()}C();export{y as Default,b as WithCheckbox,x as WithinForm,S as __namedExportsOrder,v as default};