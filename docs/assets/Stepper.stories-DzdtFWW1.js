import{a,n as t}from"./rolldown-runtime-Dxh6kD9_.js";import{f}from"./iframe-Ba-w7o7Y.js";import{t as s}from"./jsx-runtime-CKGfaFLx.js";import{t as i}from"./classnames-CNnCuON2.js";import{n,t as o}from"./lib-BrvCBaxn.js";import{r,t as c}from"./dist-C8R9pKhZ.js";import{n as l,t as u}from"./noop-7axc0jDU.js";import{n as d,t as e}from"./useFocus-CiVpAx6n.js";var p,m,h,g,_,v,y,b,x,S,C,w,T,E,D,O,k;function A(){return(A=t((()=>{p=`_stepper_11nv4_1`,m=`_button_11nv4_9`,h=`_link_11nv4_10`,g=`_wrapper_11nv4_11`,_=`_indicator_11nv4_61`,v=`_number_11nv4_74`,y=`_label_11nv4_84`,b=`_sublabel_11nv4_90`,x=`_connector_11nv4_97`,S=`_horizontal_11nv4_102`,C=`_vertical_11nv4_123`,w=`_disabled_11nv4_144`,T=`_current_11nv4_156`,E=`_done_11nv4_174`,D=`_active_11nv4_179`,O=`_clickable_11nv4_182`,k={stepper:p,button:m,link:h,wrapper:g,"visually-hidden":`_visually-hidden_11nv4_41`,"step-item":`_step-item_11nv4_52`,"step-content":`_step-content_11nv4_56`,indicator:_,number:v,"text-container":`_text-container_11nv4_78`,label:y,sublabel:b,connector:x,horizontal:S,vertical:C,disabled:w,current:T,done:E,active:D,clickable:O}})))()}function j({linkUrl:a,hasButton:t,onClick:f,voiceOverText:s,isActive:i,children:n,ref:r}){return a?P.jsx(o,{to:a,onClick:f,className:k.link,"aria-label":s,children:n}):t?P.jsx(`button`,{type:`button`,onClick:f,className:k.button,"aria-label":s,children:n}):P.jsxs(`div`,{ref:r,className:k.wrapper,tabIndex:-1,children:[P.jsx(`div`,{role:`log`,className:k[`visually-hidden`],children:i?s:P.jsx(`span`,{children:`\xA0`})}),P.jsx(`span`,{className:k[`visually-hidden`],children:s}),n]})}var M,N,P,F;function I(){return(I=t((()=>{M=a(i(),1),N=f(),n(),d(),u(),A(),P=s(),F=({steps:a,activeStep:t,orientation:f=`auto`,ref:s})=>{let i=N.useRef(null),n=s||i,[o,r]=N.useState(f===`vertical`),c=N.useRef(null),u=a.findIndex(a=>a.id===t);return N.useEffect(()=>{e(c.current)},[t]),N.useLayoutEffect(()=>{if(f!==`auto`)return r(f===`vertical`),l;let t=n.current;if(!t)return l;let s=t=>{let f=a.length*80;r(t<f)},i=t.getBoundingClientRect();if(i.width>0&&s(i.width),typeof window<`u`&&`ResizeObserver`in window){let a=new window.ResizeObserver(a=>{for(let t of a){let a=t.contentRect.width;a>0&&s(a)}});return a.observe(t),()=>{a.disconnect()}}return l},[a.length,f,n]),P.jsx(`ol`,{ref:n,className:(0,M.default)(k.stepper,o?k.vertical:k.horizontal),children:a.map((t,f)=>{let s=`disabled`;f<u?s=`done`:f===u&&(s=`current`);let i=s===`done`,n=i?t.url:void 0,o=i&&!t.url&&!!t.onClick,r=!!n||o,l={done:`terminée`,current:`active`,disabled:`à venir`}[s],d=f+1,e=`Étape ${d} : ${t.sublabel?`${t.label}, ${t.sublabel}`:t.label}, ${l}, ${d} sur ${a.length}`,p=P.jsxs(`div`,{className:k[`step-content`],"aria-hidden":`true`,children:[P.jsxs(`div`,{className:k.indicator,children:[P.jsx(`span`,{className:k.number,children:(f+1).toString()}),P.jsx(`div`,{className:(0,M.default)(k.connector,{[k.active]:s===`done`})})]}),` `,P.jsxs(`div`,{className:k[`text-container`],children:[P.jsx(`span`,{className:k.label,children:t.label}),` `,t.sublabel&&P.jsx(`span`,{className:k.sublabel,children:t.sublabel})]})]});return P.jsx(`li`,{"aria-current":s===`current`?`step`:void 0,className:(0,M.default)(k[`step-item`],k[s],{[k.clickable]:r}),children:P.jsx(j,{ref:s===`current`?c:void 0,linkUrl:n,hasButton:o,onClick:t.onClick,voiceOverText:e,isActive:s===`current`,children:p})},t.id)})})},F.displayName=`Stepper`;try{F.displayName=`Stepper`,F.__docgenInfo={description:``,displayName:`Stepper`,filePath:`/home/runner/work/pass-culture-main/pass-culture-main/pro/src/design-system/Stepper/Stepper.tsx`,methods:[],props:{steps:{defaultValue:null,declarations:[{fileName:`pro/src/design-system/Stepper/Stepper.tsx`,name:`StepperProps`}],description:``,name:`steps`,parent:{fileName:`pro/src/design-system/Stepper/Stepper.tsx`,name:`StepperProps`},required:!0,tags:{},type:{name:`StepItem[]`}},activeStep:{defaultValue:null,declarations:[{fileName:`pro/src/design-system/Stepper/Stepper.tsx`,name:`StepperProps`}],description:``,name:`activeStep`,parent:{fileName:`pro/src/design-system/Stepper/Stepper.tsx`,name:`StepperProps`},required:!0,tags:{},type:{name:`string`}},orientation:{defaultValue:{value:`auto`},declarations:[{fileName:`pro/src/design-system/Stepper/Stepper.tsx`,name:`StepperProps`}],description:`Layout direction of the stepper.
- 'auto': horizontal on desktop (if space permits, >= 80px per step), vertical on mobile.
- 'horizontal': forced horizontal layout.
- 'vertical': forced vertical layout.`,name:`orientation`,parent:{fileName:`pro/src/design-system/Stepper/Stepper.tsx`,name:`StepperProps`},required:!1,tags:{},type:{name:`enum`,raw:`"horizontal" | "vertical" | "auto"`,value:[{value:`"horizontal"`},{value:`"vertical"`},{value:`"auto"`}]}},ref:{defaultValue:null,declarations:[{fileName:`pro/src/design-system/Stepper/Stepper.tsx`,name:`StepperProps`}],description:``,name:`ref`,parent:{fileName:`pro/src/design-system/Stepper/Stepper.tsx`,name:`StepperProps`},required:!1,tags:{},type:{name:`RefObject<HTMLOListElement>`}}},tags:{}}}catch{}})))()}var L,R,z,B,V,H,U,W,G,K,q,J;function Y(){return(Y=t((()=>{r(),I(),u(),L=s(),R={title:`@/design-system/Stepper`,component:F,decorators:[c]},z=[{id:`category`,label:`Choisissez votre catégorie`,onClick:l},{id:`pricing`,label:`Définissez un tarif`,onClick:l},{id:`validation`,label:`Validez votre offre`,onClick:l}],B=[{id:`category`,label:`Choisissez votre catégorie`,sublabel:`Sélectionnez le type d’offre`,onClick:l},{id:`pricing`,label:`Définissez un tarif`,sublabel:`Saisissez les informations de prix`,onClick:l},{id:`validation`,label:`Validez votre offre`,sublabel:`Confirmez et publiez`,onClick:l}],V={args:{steps:z,activeStep:`pricing`,orientation:`horizontal`}},H={args:{steps:B,activeStep:`pricing`,orientation:`horizontal`}},U={args:{steps:z,activeStep:`pricing`,orientation:`vertical`}},W={args:{steps:B,activeStep:`pricing`,orientation:`vertical`}},G={args:{steps:[{id:`category`,label:`Choisissez votre catégorie`,sublabel:`Lien vers /category`,url:`/category`,onClick:l},{id:`pricing`,label:`Définissez un tarif`,sublabel:`Lien vers /pricing`,url:`/pricing`,onClick:l},{id:`summary`,label:`Relisez votre offre`,sublabel:`Étape en cours : pas de lien vers soi-même`,url:`/summary`},{id:`validation`,label:`Validez votre offre`,sublabel:`À venir : lien inactif`,url:`/validation`}],activeStep:`summary`,orientation:`horizontal`}},K={render:a=>L.jsxs(`div`,{style:{width:`100%`,resize:`horizontal`,overflow:`auto`,border:`1px dashed #ccc`,padding:`1rem`},children:[L.jsx(`p`,{style:{margin:`0 0 1rem 0`,fontSize:`0.875rem`,color:`#666`},children:`Redimensionnez ce bloc pour voir le composant basculer d’horizontal à vertical (seuil : 80px par étape).`}),L.jsx(F,{...a})]}),args:{steps:B,activeStep:`pricing`,orientation:`auto`}},q={args:{steps:[{id:`done`,label:`Étape 1 terminée`,sublabel:`Cliquable et validée`,onClick:()=>alert(`Clic Étape 1`)},{id:`current`,label:`Étape 2 active`,sublabel:`C’est l’étape en cours (non cliquable)`,onClick:()=>alert(`Clic Étape 2`)},{id:`upcoming`,label:`Étape 3 à venir`,sublabel:`Pas encore atteignable`,onClick:l},{id:`last`,label:`Étape 4 dernière`,sublabel:`Dernière étape`,onClick:l}],activeStep:`current`}},J=[`HorizontalSimple`,`HorizontalDetailed`,`VerticalSimple`,`VerticalDetailed`,`WithNavigationLinks`,`AutoResponsive`,`AllStatesShowcase`],V.parameters={...V.parameters,docs:{...V.parameters?.docs,source:{originalSource:`{
  args: {
    steps: mockStepsSimple,
    activeStep: 'pricing',
    orientation: 'horizontal'
  }
}`,...V.parameters?.docs?.source}}},H.parameters={...H.parameters,docs:{...H.parameters?.docs,source:{originalSource:`{
  args: {
    steps: mockStepsDetailed,
    activeStep: 'pricing',
    orientation: 'horizontal'
  }
}`,...H.parameters?.docs?.source}}},U.parameters={...U.parameters,docs:{...U.parameters?.docs,source:{originalSource:`{
  args: {
    steps: mockStepsSimple,
    activeStep: 'pricing',
    orientation: 'vertical'
  }
}`,...U.parameters?.docs?.source}}},W.parameters={...W.parameters,docs:{...W.parameters?.docs,source:{originalSource:`{
  args: {
    steps: mockStepsDetailed,
    activeStep: 'pricing',
    orientation: 'vertical'
  }
}`,...W.parameters?.docs?.source}}},G.parameters={...G.parameters,docs:{...G.parameters?.docs,source:{originalSource:`{
  args: {
    steps: [{
      id: 'category',
      label: 'Choisissez votre catégorie',
      sublabel: 'Lien vers /category',
      url: '/category',
      onClick: noop
    }, {
      id: 'pricing',
      label: 'Définissez un tarif',
      sublabel: 'Lien vers /pricing',
      url: '/pricing',
      onClick: noop
    }, {
      id: 'summary',
      label: 'Relisez votre offre',
      sublabel: 'Étape en cours : pas de lien vers soi-même',
      url: '/summary'
    }, {
      id: 'validation',
      label: 'Validez votre offre',
      sublabel: 'À venir : lien inactif',
      url: '/validation'
    }],
    activeStep: 'summary',
    orientation: 'horizontal'
  }
}`,...G.parameters?.docs?.source}}},K.parameters={...K.parameters,docs:{...K.parameters?.docs,source:{originalSource:`{
  render: args => <div style={{
    width: '100%',
    resize: 'horizontal',
    overflow: 'auto',
    border: '1px dashed #ccc',
    padding: '1rem'
  }}>
      <p style={{
      margin: '0 0 1rem 0',
      fontSize: '0.875rem',
      color: '#666'
    }}>
        Redimensionnez ce bloc pour voir le composant basculer d’horizontal à
        vertical (seuil : 80px par étape).
      </p>
      <Stepper {...args} />
    </div>,
  args: {
    steps: mockStepsDetailed,
    activeStep: 'pricing',
    orientation: 'auto'
  }
}`,...K.parameters?.docs?.source}}},q.parameters={...q.parameters,docs:{...q.parameters?.docs,source:{originalSource:`{
  args: {
    steps: [{
      id: 'done',
      label: 'Étape 1 terminée',
      sublabel: 'Cliquable et validée',
      onClick: () => alert('Clic Étape 1')
    }, {
      id: 'current',
      label: 'Étape 2 active',
      sublabel: 'C’est l’étape en cours (non cliquable)',
      onClick: () => alert('Clic Étape 2')
    }, {
      id: 'upcoming',
      label: 'Étape 3 à venir',
      sublabel: 'Pas encore atteignable',
      onClick: noop
    }, {
      id: 'last',
      label: 'Étape 4 dernière',
      sublabel: 'Dernière étape',
      onClick: noop
    }],
    activeStep: 'current'
  }
}`,...q.parameters?.docs?.source}}}})))()}Y();export{q as AllStatesShowcase,K as AutoResponsive,H as HorizontalDetailed,V as HorizontalSimple,W as VerticalDetailed,U as VerticalSimple,G as WithNavigationLinks,J as __namedExportsOrder,R as default};