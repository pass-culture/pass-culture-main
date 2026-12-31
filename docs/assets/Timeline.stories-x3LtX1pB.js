import{a,n}from"./rolldown-runtime-Dxh6kD9_.js";import{t}from"./jsx-runtime-CKGfaFLx.js";import{t as r}from"./classnames-CNnCuON2.js";import{n as i,t as e}from"./SvgIcon-8trsPR78.js";import{n as o,t as s}from"./full-validate-DR9nc_vM.js";import{n as c,t as l}from"./full-clear-DlUf-epB.js";import{n as u,t as d}from"./stroke-wrong-CpsGiqQd.js";var f;function p(){return(p=n((()=>{f=new URL(`full-ellipse-nprA6jem.svg`,import.meta.url).href})))()}var m,h,g,_;function v(){return(v=n((()=>{m=`_container_112hj_1`,h=`_line_112hj_21`,g=`_step_112hj_77`,_={container:m,"icon-line-container":`_icon-line-container_112hj_6`,"icon-container":`_icon-container_112hj_15`,line:h,"line-error":`_line-error_112hj_32`,"line-success":`_line-success_112hj_38`,"line-disabled":`_line-disabled_112hj_43`,"line-waiting":`_line-waiting_112hj_44`,"icon-error":`_icon-error_112hj_48`,"icon-success":`_icon-success_112hj_54`,"icon-waiting":`_icon-waiting_112hj_60`,"icon-disabled":`_icon-disabled_112hj_66`,"icon-wrong":`_icon-wrong_112hj_73`,step:g,"step-content":`_step-content_112hj_85`,"step-content-last":`_step-content-last_112hj_91`}})))()}var y,b,x,S,C,w;function T(){return(T=n((()=>{y=a(r(),1),c(),p(),o(),d(),i(),v(),b=t(),x=function(a){return a.SUCCESS=`SUCCESS`,a.ERROR=`ERROR`,a.WAITING=`WAITING`,a.DISABLED=`DISABLED`,a.CANCELLED=`CANCELLED`,a.REFUSED=`REFUSED`,a}({}),S=a=>{switch(a){case`SUCCESS`:return b.jsx(e,{src:s,alt:`Étape en succès`,className:_[`icon-success`]});case`ERROR`:return b.jsx(e,{src:l,alt:`Étape en erreur`,className:_[`icon-error`]});case`WAITING`:return b.jsx(e,{src:f,alt:`Étape en attente`,className:_[`icon-waiting`]});case`DISABLED`:return b.jsx(e,{src:f,alt:`Étape non disponible`,className:_[`icon-disabled`]});case`CANCELLED`:return b.jsx(e,{src:l,alt:`Étape annulée`,className:_[`icon-error`]});case`REFUSED`:return b.jsx(e,{src:u,className:_[`icon-wrong`],alt:`Étape refusée`});default:throw Error(`Unsupported step type: ${a}`)}},C=(a,n)=>{if(n!==void 0){if(a===`ERROR`)return(0,y.default)(_.line,_[`line-error`]);if(a===`SUCCESS`)return(0,y.default)(_.line,_[`line-success`]);if(a===`WAITING`)return(0,y.default)(_.line,_[`line-waiting`]);switch(n){case`SUCCESS`:return(0,y.default)(_.line,_[`line-success`]);case`ERROR`:return(0,y.default)(_.line,_[`line-error`]);case`WAITING`:return(0,y.default)(_.line,_[`line-waiting`]);case`DISABLED`:return(0,y.default)(_.line,_[`line-disabled`])}}},w=({steps:a})=>b.jsx(`ol`,{className:_.container,children:a.map((n,t)=>{let r=a[t+1]?.type,i=t===a.length-1;return b.jsxs(`li`,{className:_.step,children:[b.jsxs(`div`,{className:_[`icon-line-container`],children:[b.jsx(`div`,{className:_[`icon-container`],children:S(n.type)}),b.jsx(`div`,{className:C(n.type,r)})]}),b.jsx(`div`,{className:(0,y.default)(_[`step-content`],{[_[`step-content-last`]]:i}),children:n.content})]},`${n.type}-${t}`)})});try{w.displayName=`Timeline`,w.__docgenInfo={description:`The Timeline component is used to display a sequence of steps in a timeline.
Each step can represent different statuses such as success, error, waiting, etc.

---
**Important: Use the \`steps\` prop to provide the list of steps in the timeline.**
---`,displayName:`Timeline`,filePath:`/home/runner/work/pass-culture-main/pass-culture-main/pro/src/ui-kit/Timeline/Timeline.tsx`,methods:[],props:{steps:{defaultValue:null,declarations:[{fileName:`pro/src/ui-kit/Timeline/Timeline.tsx`,name:`TimelineProps`}],description:`An array of timeline steps to be displayed.`,name:`steps`,parent:{fileName:`pro/src/ui-kit/Timeline/Timeline.tsx`,name:`TimelineProps`},required:!0,tags:{},type:{name:`TimelineStep[]`}}},tags:{param:`props - The props for the Timeline component.`,returns:`The rendered Timeline component.`,example:`<Timeline
  steps={[
    { type: TimelineStepType.SUCCESS, content: 'Step 1 completed' },
    { type: TimelineStepType.ERROR, content: 'Step 2 failed' },
    { type: TimelineStepType.WAITING, content: 'Step 3 pending' }
  ]}
/>`}}}catch{}})))()}var E,D,O,k;function A(){return(A=n((()=>{T(),E={title:`@/ui-kit/Timeline`,component:w},D={args:{steps:[{type:x.SUCCESS,content:`Tout s’est bien passé`},{type:x.SUCCESS,content:`Ça a marché, nous sommes sauvés !`},{type:x.WAITING,content:`En attente de validation par notre PO et UX préférée`},{type:x.DISABLED,content:`Cette étape n’est pas encore disponible...`},{type:x.DISABLED,content:`Celle-ci non plus d’ailleurs`}]}},O={args:{steps:[{type:x.SUCCESS,content:`C’est l’histoire d’un homme qui tombe d’un immeuble de 50 étages`},{type:x.SUCCESS,content:`Le mec, au fur et à mesure de sa chute, il se répète sans cesse pour se rassurer : "Jusqu’ici tout va bien"`},{type:x.SUCCESS,content:`"Jusqu’ici tout va bien"`},{type:x.SUCCESS,content:`"Jusqu’ici tout va bien"`},{type:x.SUCCESS,content:`"Jusqu’ici tout va bien"`},{type:x.ERROR,content:`Mais l’important, c’est pas la chute. C’est l’atterrissage.`}]}},k=[`Default`,`WithError`],D.parameters={...D.parameters,docs:{...D.parameters?.docs,source:{originalSource:`{
  args: {
    steps: [{
      type: TimelineStepType.SUCCESS,
      content: 'Tout s’est bien passé'
    }, {
      type: TimelineStepType.SUCCESS,
      content: 'Ça a marché, nous sommes sauvés !'
    }, {
      type: TimelineStepType.WAITING,
      content: 'En attente de validation par notre PO et UX préférée'
    }, {
      type: TimelineStepType.DISABLED,
      content: 'Cette étape n’est pas encore disponible...'
    }, {
      type: TimelineStepType.DISABLED,
      content: 'Celle-ci non plus d’ailleurs'
    }]
  }
}`,...D.parameters?.docs?.source}}},O.parameters={...O.parameters,docs:{...O.parameters?.docs,source:{originalSource:`{
  args: {
    steps: [{
      type: TimelineStepType.SUCCESS,
      content: 'C’est l’histoire d’un homme qui tombe d’un immeuble de 50 étages'
    }, {
      type: TimelineStepType.SUCCESS,
      content: 'Le mec, au fur et à mesure de sa chute, il se répète sans cesse pour se rassurer : "Jusqu’ici tout va bien"'
    }, {
      type: TimelineStepType.SUCCESS,
      content: '"Jusqu’ici tout va bien"'
    }, {
      type: TimelineStepType.SUCCESS,
      content: '"Jusqu’ici tout va bien"'
    }, {
      type: TimelineStepType.SUCCESS,
      content: '"Jusqu’ici tout va bien"'
    }, {
      type: TimelineStepType.ERROR,
      content: 'Mais l’important, c’est pas la chute. C’est l’atterrissage.'
    }]
  }
}`,...O.parameters?.docs?.source}}}})))()}A();export{D as Default,O as WithError,k as __namedExportsOrder,E as default};