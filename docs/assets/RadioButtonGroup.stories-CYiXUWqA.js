import{a as e,n as t}from"./rolldown-runtime-Dxh6kD9_.js";import{f as n}from"./iframe-XWn-yNi1.js";import{t as r}from"./jsx-runtime-DclU3Yl9.js";import{t as i}from"./classnames-CNnCuON2.js";import{n as a,t as o}from"./SvgIcon-BMxY-FFH.js";import{n as s,r as c}from"./FormLayoutSideComponentContext-CmcnLv5A.js";import{n as l,r as u}from"./Tag-DKPMRagR.js";import{n as d,t as f}from"./full-error-BxwpVkBW.js";import{n as p,t as m}from"./assertOrFrontendError-2OM20l2h.js";import{n as h,t as g}from"./stroke-date-fgOpRo-O.js";import{n as _,t as v}from"./dog-Cmitye4M.js";import{n as y,t as b}from"./light.web-B0R1micy.js";import{n as x,t as S}from"./RadioButton-Cf7fsaVZ.js";var C;function w(){return(w=t((()=>{C={"radio-button-group":`_radio-button-group_os9br_1`,"radio-button-group-legend":`_radio-button-group-legend_os9br_6`,"visually-hidden":`_visually-hidden_os9br_12`,"radio-button-group-description":`_radio-button-group-description_os9br_24`,"label-as-text":`_label-as-text_os9br_32`,"radio-button-group-error":`_radio-button-group-error_os9br_38`,"radio-button-group-error-icon":`_radio-button-group-error-icon_os9br_48`,"radio-button-group-options":`_radio-button-group-options_os9br_55`,"display-horizontal":`_display-horizontal_os9br_62`,"sizing-fill":`_sizing-fill_os9br_62`,"radio-button-group-option":`_radio-button-group-option_os9br_55`,"display-vertical":`_display-vertical_os9br_66`,"variant-detailed":`_variant-detailed_os9br_72`,"display-grid":`_display-grid_os9br_75`}})))()}var T,E,D,O;function k(){return(k=t((()=>{T=e(i(),1),E=n(),s(),p(),x(),d(),a(),w(),D=r(),O=({name:e,label:t,options:n,description:r,error:i,variant:a=`default`,sizing:s=`fill`,display:l=`vertical`,disabled:u=!1,checkedOption:d,asset:p,onChange:h,onBlur:g,describedBy:_,hideLabel:v})=>{let y=c(),b=(0,E.useId)(),x=(0,E.useId)(),w=[i?b:``,r?x:``,_??``,y??``].filter(Boolean).join(` `),O=typeof t==`string`,k=n.map(e=>e.value);m(new Set(k).size===k.length,`RadioButtonGroup options must have unique values.`);let A=l===`grid`?`fill`:s;return(0,D.jsxs)(`fieldset`,{"aria-describedby":w||void 0,"aria-invalid":!!i||void 0,className:(0,T.default)(C[`radio-button-group`],{[C[`label-as-text`]]:O}),children:[(0,D.jsx)(`legend`,{className:(0,T.default)(C[`radio-button-group-legend`],{[C[`visually-hidden`]]:v}),children:t}),(0,D.jsxs)(`div`,{className:C[`radio-button-group-header`],children:[r&&(0,D.jsx)(`p`,{id:x,className:C[`radio-button-group-description`],"aria-live":`polite`,children:r}),(0,D.jsx)(`div`,{role:`alert`,id:b,children:i&&(0,D.jsxs)(`p`,{className:C[`radio-button-group-error`],children:[(0,D.jsx)(o,{className:C[`radio-button-group-error-icon`],src:f,alt:`Erreur`}),i]})})]}),(0,D.jsx)(`div`,{className:(0,T.default)(C[`radio-button-group-options`],C[`display-${l}`],C[`sizing-${A}`],C[`variant-${a}`]),children:n.map(t=>(0,D.jsx)(`div`,{className:C[`radio-button-group-option`],children:(0,D.jsx)(S,{name:e,variant:a,sizing:A,"aria-invalid":!!i||void 0,disabled:u,hasError:!!i,onChange:h,onBlur:g,asset:p,...t,...h&&{checked:d===t.value}})},t.value))})]})};try{O.displayName=`RadioButtonGroup`,O.__docgenInfo={description:``,displayName:`RadioButtonGroup`,filePath:`/home/runner/work/pass-culture-main/pass-culture-main/pro/src/design-system/RadioButtonGroup/RadioButtonGroup.tsx`,methods:[],props:{display:{defaultValue:{value:`vertical`},declarations:[{fileName:`pro/src/design-system/RadioButtonGroup/RadioButtonGroup.tsx`,name:`TypeLiteral`},{fileName:`pro/src/design-system/RadioButtonGroup/RadioButtonGroup.tsx`,name:`TypeLiteral`}],description:`Display style of the radio button group, defaults to 'vertical'
Lays options out in equal-width columns, radio buttons always fill their cell`,name:`display`,required:!1,tags:{},type:{name:`enum`,raw:`"grid" | "horizontal" | "vertical"`,value:[{value:`"grid"`},{value:`"horizontal"`},{value:`"vertical"`}]}},sizing:{defaultValue:{value:`fill`},declarations:[{fileName:`pro/src/design-system/RadioButtonGroup/RadioButtonGroup.tsx`,name:`TypeLiteral`},{fileName:`pro/src/design-system/RadioButtonGroup/RadioButtonGroup.tsx`,name:`TypeLiteral`}],description:`Sizing of the radio buttons (applied to all), defaults to 'fill'`,name:`sizing`,required:!1,tags:{},type:{name:`enum`,raw:`RadioButtonSizing`,value:[{value:`"fill"`},{value:`"hug"`}]}},name:{defaultValue:null,declarations:[{fileName:`pro/src/design-system/RadioButtonGroup/RadioButtonGroup.tsx`,name:`TypeLiteral`}],description:`Name of the radio button group, binding all radio buttons together`,name:`name`,required:!0,tags:{},type:{name:`string`}},label:{defaultValue:null,declarations:[{fileName:`pro/src/design-system/RadioButtonGroup/RadioButtonGroup.tsx`,name:`TypeLiteral`}],description:`Label for the radio button group`,name:`label`,required:!0,tags:{},type:{name:`ReactNode`}},options:{defaultValue:null,declarations:[{fileName:`pro/src/design-system/RadioButtonGroup/RadioButtonGroup.tsx`,name:`TypeLiteral`}],description:`List of options as radio buttons`,name:`options`,required:!0,tags:{},type:{name:`Omit<RadioButtonProps, "name">[]`}},description:{defaultValue:null,declarations:[{fileName:`pro/src/design-system/RadioButtonGroup/RadioButtonGroup.tsx`,name:`TypeLiteral`}],description:``,name:`description`,required:!1,tags:{},type:{name:`string`}},error:{defaultValue:null,declarations:[{fileName:`pro/src/design-system/RadioButtonGroup/RadioButtonGroup.tsx`,name:`TypeLiteral`}],description:`Error message for the radio button group`,name:`error`,required:!1,tags:{},type:{name:`string`}},variant:{defaultValue:{value:`default`},declarations:[{fileName:`pro/src/design-system/RadioButtonGroup/RadioButtonGroup.tsx`,name:`TypeLiteral`}],description:`Variant of the radio buttons (applied to all), defaults to 'default'`,name:`variant`,required:!1,tags:{},type:{name:`enum`,raw:`RadioButtonVariant`,value:[{value:`"default"`},{value:`"detailed"`}]}},asset:{defaultValue:null,declarations:[{fileName:`pro/src/design-system/RadioButtonGroup/RadioButtonGroup.tsx`,name:`TypeLiteral`}],description:`Asset of the radio buttons (applied to all), displayed when variant is 'detailed'`,name:`asset`,required:!1,tags:{},type:{name:`AssetProps`}},checkedOption:{defaultValue:null,declarations:[{fileName:`pro/src/design-system/RadioButtonGroup/RadioButtonGroup.tsx`,name:`TypeLiteral`}],description:`Selected option, required if the group is non-controlled`,name:`checkedOption`,required:!1,tags:{},type:{name:`string`}},disabled:{defaultValue:{value:`false`},declarations:[{fileName:`pro/src/design-system/RadioButtonGroup/RadioButtonGroup.tsx`,name:`TypeLiteral`}],description:`If the radio button group is disabled, making all options unselectable`,name:`disabled`,required:!1,tags:{},type:{name:`boolean`}},onChange:{defaultValue:null,declarations:[{fileName:`pro/src/design-system/RadioButtonGroup/RadioButtonGroup.tsx`,name:`TypeLiteral`}],description:`Event handler for change`,name:`onChange`,required:!1,tags:{},type:{name:`((event: ChangeEvent<HTMLInputElement, Element>) => void)`}},onBlur:{defaultValue:null,declarations:[{fileName:`pro/src/design-system/RadioButtonGroup/RadioButtonGroup.tsx`,name:`TypeLiteral`}],description:`Event handler for blur`,name:`onBlur`,required:!1,tags:{},type:{name:`((event: FocusEvent<HTMLInputElement, Element>) => void)`}},describedBy:{defaultValue:null,declarations:[{fileName:`pro/src/design-system/RadioButtonGroup/RadioButtonGroup.tsx`,name:`TypeLiteral`}],description:``,name:`describedBy`,required:!1,tags:{},type:{name:`string`}},hideLabel:{defaultValue:null,declarations:[{fileName:`pro/src/design-system/RadioButtonGroup/RadioButtonGroup.tsx`,name:`TypeLiteral`}],description:``,name:`hideLabel`,required:!1,tags:{},type:{name:`boolean`}}},tags:{}}}catch{}})))()}var A,j,M,N,P,F,I,L,R,z,B,V,H,U,W,G,K,q,J,Y,X;function Z(){return(Z=t((()=>{A=n(),x(),u(),g(),_(),k(),b(),j=r(),M={title:`@/design-system/RadioButtonGroup`,component:O},N=[{label:`Option 1`,name:`group1`,description:`Description 1`,value:`1`},{label:`Option 2`,name:`group1`,description:`Description 2 that is a little longer...`,value:`2`},{label:`Option 3`,name:`group1`,description:`Description 3`,value:`3`}],P={label:`Option 4`,name:`group1`,description:`Description 4`,value:`4`,collapsed:(0,j.jsxs)(`div`,{style:{display:`flex`,flexDirection:`row`,gap:16},children:[(0,j.jsx)(S,{name:`subchoice`,label:`Sous-label 1`,value:`1`}),(0,j.jsx)(S,{name:`subchoice`,label:`Sous-label 2`,value:`2`})]})},F={args:{name:`radio-button-group`,label:`Radio Button Group`,options:N}},I={args:{name:`radio-button-group`,label:`Detailed Radio Button Group`,variant:`detailed`,options:N}},L={args:{name:`radio-button-group`,label:`Detailed Radio Button Group`,variant:`detailed`,sizing:`hug`,options:N}},R={args:{name:`radio-button-group`,label:`Horizontal Radio Button Group`,variant:`detailed`,display:`horizontal`,sizing:`fill`,options:N}},z={args:{name:`radio-button-group`,label:`Hugged Horizontal Radio Button Group`,variant:`detailed`,display:`horizontal`,sizing:`hug`,options:N}},B={args:{name:`radio-button-group`,label:`Grid Radio Button Group`,variant:`detailed`,display:`grid`,options:N.concat({label:`Option 4`,name:`group1`,description:`Description 4 slightly longer`,value:`4`})}},V={args:{name:`radio-button-group`,label:`Disabled Radio Button Group`,disabled:!0,variant:`detailed`,options:N}},H={args:{name:`radio-button-group`,label:`Radio Button Group with Description`,description:`This is a description for the radio button group.`,options:N}},U={args:{name:`radio-button-group`,label:(0,j.jsx)(`h2`,{style:{fontFamily:y.typography.title2.fontFamily,lineHeight:y.typography.title2.lineHeight,fontSize:y.typography.title2.fontSize},children:`Radio Button Group with Heading Tag as Title`}),options:N,description:`This is a description for the radio button group.`}},W={args:{name:`radio-button-group`,label:`Radio Button Group with Error`,error:`This is an error message.`,options:N}},G={args:{name:`radio-button-group`,label:`Radio Button Group with Common Tag`,variant:`detailed`,asset:{variant:`tag`,tag:{label:`Tag`,variant:l.SUCCESS}},options:N}},K={args:{name:`radio-button-group`,label:`Radio Button Group with Common Text`,variant:`detailed`,asset:{variant:`text`,text:`19€`},options:N}},q={args:{name:`radio-button-group`,label:`Radio Button Group with Common Icon`,variant:`detailed`,asset:{variant:`icon`,src:h},options:N}},J={args:{name:`radio-button-group`,label:`Radio Button Group with Common Image`,variant:`detailed`,asset:{variant:`image`,src:v,size:`s`},options:N}},Y={render:()=>{let[e,t]=(0,A.useState)(P.value);return(0,j.jsx)(O,{name:`radio-button-group`,label:`Radio Button Group with Collapsed Option`,variant:`detailed`,checkedOption:e,onChange:e=>t(e.target.value),options:[...N,P]})}},X=[`Default`,`Detailed`,`DetailedHugged`,`FilledHorizontalDisplay`,`HuggedHorizontalDisplay`,`GridDisplay`,`Disabled`,`WithDescription`,`WithHeadingTagAsTitle`,`WithError`,`WithCommonTag`,`WithCommonText`,`WithCommonIcon`,`WithCommonImage`,`WithCollapsed`],F.parameters={...F.parameters,docs:{...F.parameters?.docs,source:{originalSource:`{
  args: {
    name: 'radio-button-group',
    label: 'Radio Button Group',
    options
  }
}`,...F.parameters?.docs?.source}}},I.parameters={...I.parameters,docs:{...I.parameters?.docs,source:{originalSource:`{
  args: {
    name: 'radio-button-group',
    label: 'Detailed Radio Button Group',
    variant: 'detailed',
    options
  }
}`,...I.parameters?.docs?.source}}},L.parameters={...L.parameters,docs:{...L.parameters?.docs,source:{originalSource:`{
  args: {
    name: 'radio-button-group',
    label: 'Detailed Radio Button Group',
    variant: 'detailed',
    sizing: 'hug',
    options
  }
}`,...L.parameters?.docs?.source}}},R.parameters={...R.parameters,docs:{...R.parameters?.docs,source:{originalSource:`{
  args: {
    name: 'radio-button-group',
    label: 'Horizontal Radio Button Group',
    variant: 'detailed',
    display: 'horizontal',
    sizing: 'fill',
    options
  }
}`,...R.parameters?.docs?.source}}},z.parameters={...z.parameters,docs:{...z.parameters?.docs,source:{originalSource:`{
  args: {
    name: 'radio-button-group',
    label: 'Hugged Horizontal Radio Button Group',
    variant: 'detailed',
    display: 'horizontal',
    sizing: 'hug',
    options
  }
}`,...z.parameters?.docs?.source}}},B.parameters={...B.parameters,docs:{...B.parameters?.docs,source:{originalSource:`{
  args: {
    name: 'radio-button-group',
    label: 'Grid Radio Button Group',
    variant: 'detailed',
    display: 'grid',
    options: options.concat({
      label: 'Option 4',
      name: 'group1',
      description: 'Description 4 slightly longer',
      value: '4'
    })
  }
}`,...B.parameters?.docs?.source}}},V.parameters={...V.parameters,docs:{...V.parameters?.docs,source:{originalSource:`{
  args: {
    name: 'radio-button-group',
    label: 'Disabled Radio Button Group',
    disabled: true,
    variant: 'detailed',
    options
  }
}`,...V.parameters?.docs?.source}}},H.parameters={...H.parameters,docs:{...H.parameters?.docs,source:{originalSource:`{
  args: {
    name: 'radio-button-group',
    label: 'Radio Button Group with Description',
    description: 'This is a description for the radio button group.',
    options
  }
}`,...H.parameters?.docs?.source}}},U.parameters={...U.parameters,docs:{...U.parameters?.docs,source:{originalSource:`{
  args: {
    name: 'radio-button-group',
    label: <h2 style={{
      fontFamily: theme.typography.title2.fontFamily,
      lineHeight: theme.typography.title2.lineHeight,
      fontSize: theme.typography.title2.fontSize
    }}>Radio Button Group with Heading Tag as Title</h2>,
    options,
    description: 'This is a description for the radio button group.'
  }
}`,...U.parameters?.docs?.source}}},W.parameters={...W.parameters,docs:{...W.parameters?.docs,source:{originalSource:`{
  args: {
    name: 'radio-button-group',
    label: 'Radio Button Group with Error',
    error: 'This is an error message.',
    options
  }
}`,...W.parameters?.docs?.source}}},G.parameters={...G.parameters,docs:{...G.parameters?.docs,source:{originalSource:`{
  args: {
    name: 'radio-button-group',
    label: 'Radio Button Group with Common Tag',
    variant: 'detailed',
    asset: {
      variant: 'tag',
      tag: {
        label: 'Tag',
        variant: TagVariant.SUCCESS
      }
    },
    options
  }
}`,...G.parameters?.docs?.source}}},K.parameters={...K.parameters,docs:{...K.parameters?.docs,source:{originalSource:`{
  args: {
    name: 'radio-button-group',
    label: 'Radio Button Group with Common Text',
    variant: 'detailed',
    asset: {
      variant: 'text',
      text: '19€'
    },
    options
  }
}`,...K.parameters?.docs?.source}}},q.parameters={...q.parameters,docs:{...q.parameters?.docs,source:{originalSource:`{
  args: {
    name: 'radio-button-group',
    label: 'Radio Button Group with Common Icon',
    variant: 'detailed',
    asset: {
      variant: 'icon',
      src: strokeDateIcon
    },
    options
  }
}`,...q.parameters?.docs?.source}}},J.parameters={...J.parameters,docs:{...J.parameters?.docs,source:{originalSource:`{
  args: {
    name: 'radio-button-group',
    label: 'Radio Button Group with Common Image',
    variant: 'detailed',
    asset: {
      variant: 'image',
      src: imageDemo,
      size: 's'
    },
    options
  }
}`,...J.parameters?.docs?.source}}},Y.parameters={...Y.parameters,docs:{...Y.parameters?.docs,source:{originalSource:`{
  render: () => {
    const [checkedOption, setCheckedOption] = useState<string>(collapsedOption.value);
    return <RadioButtonGroup name="radio-button-group" label="Radio Button Group with Collapsed Option" variant="detailed" checkedOption={checkedOption} onChange={e => setCheckedOption(e.target.value)} options={[...options, collapsedOption]} />;
  }
}`,...Y.parameters?.docs?.source}}}})))()}Z();export{F as Default,I as Detailed,L as DetailedHugged,V as Disabled,R as FilledHorizontalDisplay,B as GridDisplay,z as HuggedHorizontalDisplay,Y as WithCollapsed,q as WithCommonIcon,J as WithCommonImage,G as WithCommonTag,K as WithCommonText,H as WithDescription,W as WithError,U as WithHeadingTagAsTitle,X as __namedExportsOrder,M as default};