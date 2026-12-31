import{n as e}from"./rolldown-runtime-Dxh6kD9_.js";import{f}from"./iframe-DWb6e-f0.js";import{t}from"./jsx-runtime-CKGfaFLx.js";import{n,t as i}from"./TextInput-WYACu9zm.js";import{n as u,t as o}from"./Checkbox-DiE9v7B3.js";import{a,c,n as l,s}from"./index.esm-Cy_xEQ92.js";var d,r,p;function m(){return(m=e((()=>{d=f(),u(),n(),r=t(),p=({label:e=`Quantité`,name:f=`quantity`,onChange:t,onBlur:n,disabled:u,required:a,requiredIndicator:c,min:l=0,max:s=1e6,value:p,error:m,ariaLabel:h})=>{let g=d.useRef(null),_=`${f}.unlimited`,v=d.useRef(null),y=p!==0&&!p,[b,x]=d.useState(y);return d.useEffect(()=>{let e=document.activeElement===v.current;!b&&e&&g.current?.focus()},[b]),d.useEffect(()=>{b!==y&&x(y)},[y]),r.jsx(i,{ref:g,name:f,label:e,required:a,requiredIndicator:c,disabled:u,type:`number`,min:l,max:s,step:1,extension:r.jsx(o,{ref:v,label:`Illimité`,name:_,onChange:()=>{let e=`${l}`;b||(e=``),t?.({target:{value:e}}),g.current&&(g.current.value=e),x(e=>!e)},checked:b,disabled:u}),onChange:e=>{e.target.validity.badInput||((e.target.value&&/[,.]/.test(e.target.value)||e.target.validity.badInput)&&(e.target.value=e.target.value.split(`.`)[0].split(`,`)[0]),t?.(e),x(e.target.value===``))},onBlur:n,value:b?``:p?.toString()??``,error:m,"aria-label":h,onKeyDown:e=>{[`.`,`,`].includes(e.key)&&e.preventDefault()}})};try{p.displayName=`QuantityInput`,p.__docgenInfo={description:`The QuantityInput component is a combination of a TextInput and a BaseCheckbox to define quantities.
An undefined quantity is meant to be interpreted as unlimited.`,displayName:`QuantityInput`,filePath:`/home/runner/work/pass-culture-main/pass-culture-main/pro/src/ui-kit/form/QuantityInput/QuantityInput.tsx`,methods:[],props:{disabled:{defaultValue:null,declarations:[{fileName:`pro/src/design-system/TextInput/TextInput.tsx`,name:`TypeLiteral`}],description:``,name:`disabled`,required:!1,tags:{},type:{name:`boolean`}},required:{defaultValue:null,declarations:[{fileName:`pro/src/design-system/TextInput/TextInput.tsx`,name:`TypeLiteral`}],description:``,name:`required`,required:!1,tags:{},type:{name:`boolean`}},requiredIndicator:{defaultValue:null,declarations:[{fileName:`pro/src/design-system/TextInput/TextInput.tsx`,name:`TypeLiteral`}],description:``,name:`requiredIndicator`,required:!1,tags:{},type:{name:`enum`,raw:`RequiredIndicator`,value:[{value:`"symbol"`},{value:`"explicit"`},{value:`"hidden"`}]}},label:{defaultValue:{value:`Quantité`},declarations:[{fileName:`pro/src/ui-kit/form/QuantityInput/QuantityInput.tsx`,name:`TypeLiteral`}],description:`A label for the text input.`,name:`label`,required:!1,tags:{},type:{name:`string`}},name:{defaultValue:{value:`quantity`},declarations:[{fileName:`pro/src/ui-kit/form/QuantityInput/QuantityInput.tsx`,name:`TypeLiteral`}],description:`The name of the input, mind what's being used in the form.`,name:`name`,required:!1,tags:{},type:{name:`string`}},onChange:{defaultValue:null,declarations:[{fileName:`pro/src/ui-kit/form/QuantityInput/QuantityInput.tsx`,name:`TypeLiteral`}],description:`A callback when the quantity changes.`,name:`onChange`,required:!1,tags:{},type:{name:`ChangeEventHandler<HTMLInputElement, HTMLInputElement>`}},onBlur:{defaultValue:null,declarations:[{fileName:`pro/src/ui-kit/form/QuantityInput/QuantityInput.tsx`,name:`TypeLiteral`}],description:`A callback when the quantity text input is blurred.`,name:`onBlur`,required:!1,tags:{},type:{name:`FocusEventHandler<HTMLInputElement>`}},value:{defaultValue:null,declarations:[{fileName:`pro/src/ui-kit/form/QuantityInput/QuantityInput.tsx`,name:`TypeLiteral`}],description:"The quantity value. Should be `undefined` if the quantity is unlimited.",name:`value`,required:!1,tags:{},type:{name:`number | null`}},min:{defaultValue:{value:`0`},declarations:[{fileName:`pro/src/ui-kit/form/QuantityInput/QuantityInput.tsx`,name:`TypeLiteral`}],description:`The minimum value allowed for the quantity. Make sure it matches validation schema.`,name:`min`,required:!1,tags:{},type:{name:`number`}},max:{defaultValue:{value:`1000000`},declarations:[{fileName:`pro/src/ui-kit/form/QuantityInput/QuantityInput.tsx`,name:`TypeLiteral`}],description:`The maximum value allowed for the quantity. Make sure it matches validation schema.`,name:`max`,required:!1,tags:{},type:{name:`number`}},error:{defaultValue:null,declarations:[{fileName:`pro/src/ui-kit/form/QuantityInput/QuantityInput.tsx`,name:`TypeLiteral`}],description:``,name:`error`,required:!1,tags:{},type:{name:`string`}},ariaLabel:{defaultValue:null,declarations:[{fileName:`pro/src/ui-kit/form/QuantityInput/QuantityInput.tsx`,name:`TypeLiteral`}],description:``,name:`ariaLabel`,required:!1,tags:{},type:{name:`string`}}},tags:{example:`<QuantityInput
  label="Quantity"
  name="quantity"
  min={0}
  onChange={(value) => console.log(value)}
/>`}}}catch{}})))()}var h,g,_,v,y,b,x;function S(){return(S=e((()=>{a(),m(),h=t(),g=({children:e})=>{let f=s({defaultValues:{myField:100}});return h.jsx(l,{...f,children:h.jsx(`form`,{children:e})})},_={title:`@/ui-kit/forms/QuantityInput`,component:p},v={args:{name:`quantity`,label:`Quantité`}},y={args:{name:`quantity`,label:`Quantité`,required:!0}},b={args:{name:`quantity`,label:`Quantity`,min:10},decorators:[e=>h.jsx(g,{children:h.jsx(e,{})})],render:e=>{let{setValue:f,watch:t}=c();return h.jsx(p,{...e,value:t(`myField`),onChange:e=>{f(`myField`,e.target.value?Number(e.target.value):void 0)}})}},x=[`Default`,`Required`,`WithinForm`],v.parameters={...v.parameters,docs:{...v.parameters?.docs,source:{originalSource:`{
  args: {
    name: 'quantity',
    label: 'Quantité'
  }
}`,...v.parameters?.docs?.source}}},y.parameters={...y.parameters,docs:{...y.parameters?.docs,source:{originalSource:`{
  args: {
    name: 'quantity',
    label: 'Quantité',
    required: true
  }
}`,...y.parameters?.docs?.source}}},b.parameters={...b.parameters,docs:{...b.parameters?.docs,source:{originalSource:`{
  args: {
    name: 'quantity',
    label: 'Quantity',
    min: 10
  },
  decorators: [(Story: any) => <Wrapper>
        <Story />
      </Wrapper>],
  render: (args: any) => {
    const {
      setValue,
      watch
    } = useFormContext<{
      myField?: number;
    }>();
    return <QuantityInput {...args} value={watch('myField')} onChange={e => {
      setValue('myField', e.target.value ? Number(e.target.value) : undefined);
    }}></QuantityInput>;
  }
}`,...b.parameters?.docs?.source}}}})))()}S();export{v as Default,y as Required,b as WithinForm,x as __namedExportsOrder,_ as default};