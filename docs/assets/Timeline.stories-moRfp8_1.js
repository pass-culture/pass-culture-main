import{a as e,n as t}from"./rolldown-runtime-Dxh6kD9_.js";import{t as n}from"./jsx-runtime-DclU3Yl9.js";import{t as r}from"./classnames-CNnCuON2.js";import{n as i,t as a}from"./SvgIcon-BMxY-FFH.js";import{n as o,t as s}from"./full-validate-DMPOqDmD.js";import{n as ee,t as c}from"./full-clear-i7EHiO_z.js";import{n as l,t as u}from"./full-edit-DTvXjXDJ.js";import{n as d,r as f,t as p}from"./Banner-XOM5tYA7.js";import{i as m,n as h,r as g,t as _}from"./full-wait-6z1s3z4k.js";import{n as v,t as y}from"./full-star-CoHO1rvI.js";var b,x,S,C,w,T,E,D,O,k,A,j,M,N,P;function F(){return(F=t((()=>{b=`_timeline_p2u0c_1`,x=`_step_p2u0c_10`,S=`_current_p2u0c_16`,C=`_success_p2u0c_16`,w=`_pending_p2u0c_20`,T=`_error_p2u0c_24`,E=`_passed_p2u0c_28`,D=`_future_p2u0c_32`,O=`_line_p2u0c_37`,k=`_node_p2u0c_47`,A=`_icon_p2u0c_65`,j=`_dot_p2u0c_70`,M=`_connector_p2u0c_82`,N=`_content_p2u0c_93`,P={timeline:b,step:x,current:S,success:C,pending:w,error:T,passed:E,future:D,line:O,node:k,icon:A,dot:j,connector:M,content:N,"visually-hidden":`_visually-hidden_p2u0c_105`}})))()}var I,L,R,z,B,V,H;function U(){return(U=t((()=>{I=e(r(),1),ee(),o(),h(),i(),F(),L=n(),R={success:s,pending:_,error:c},z={passed:{default:`passée`,success:`validée`,pending:`passée, en attente`,error:`passée, en erreur`},current:{default:`en cours`,success:`en cours, validée`,pending:`en cours, en attente`,error:`en cours, en erreur`}},B=(e,t)=>e===`future`?`à venir`:z[e][t],V=({state:e,icon:t})=>e==="default"?t?(0,L.jsx)(a,{src:t,width:`16`,className:P.icon}):(0,L.jsx)(`span`,{className:P.dot}):(0,L.jsx)(a,{src:R[e],width:`16`,className:P.icon}),H=({steps:e,reversed:t=!1})=>(0,L.jsx)(`ol`,{className:P.timeline,reversed:t,children:e.map((n,r)=>{let i=n.state??`default`,a=t?e.length-r:r+1,o=r===e.length-1;return(0,L.jsxs)(`li`,{className:(0,I.default)(P.step,P[n.time],P[i]),children:[(0,L.jsxs)(`div`,{className:P.line,"aria-hidden":`true`,children:[(0,L.jsx)(`div`,{className:P.node,children:(0,L.jsx)(V,{state:i,icon:n.icon})}),!o&&(0,L.jsx)(`div`,{className:P.connector})]}),(0,L.jsxs)(`div`,{className:P.content,children:[(0,L.jsx)(`span`,{className:P[`visually-hidden`],children:`Étape ${a} sur ${e.length}, ${B(n.time,i)}, `}),n.content]})]},r)})});try{H.displayName=`Timeline`,H.__docgenInfo={description:`The Timeline displays a vertical sequence of steps, to show a chronology
or the progress of a journey. Unlike the Stepper, it is not navigable:
only the interactive elements placed in the steps content are.

Each step is announced to screen readers as
« Étape [number] sur [total], [state], [content] ».`,displayName:`Timeline`,filePath:`/home/runner/work/pass-culture-main/pass-culture-main/pro/src/design-system/Timeline/Timeline.tsx`,methods:[],props:{steps:{defaultValue:null,declarations:[{fileName:`pro/src/design-system/Timeline/Timeline.tsx`,name:`TypeLiteral`}],description:`The steps, in display order. A timeline has at least 2 steps.`,name:`steps`,required:!0,tags:{},type:{name:`TimelineStep[]`}},reversed:{defaultValue:{value:`false`},declarations:[{fileName:`pro/src/design-system/Timeline/Timeline.tsx`,name:`TypeLiteral`}],description:"Numbers the steps in descending order (native `reversed` attribute of `<ol>`),\ne.g. when the most recent step is displayed first.",name:`reversed`,required:!1,tags:{},type:{name:`boolean`}}},tags:{example:`<Timeline
  steps={[
    { time: 'passed', state: 'success', content: 'Offre publiée' },
    { time: 'current', content: 'Offre en cours de validation' },
    { time: 'future', content: 'Offre validée' },
  ]}
/>`}}}catch{}})))()}var W,G,K,q,J,Y,X,Z,Q;function $(){return($=t((()=>{f(),l(),m(),v(),U(),W=n(),G={title:`@/design-system/Timeline`,component:H},K={args:{steps:[{time:`passed`,state:`success`,content:`Compte créé`},{time:`passed`,content:`Offre créée`},{time:`current`,content:`Offre en cours de validation`},{time:`future`,content:`Offre validée`}]}},q={args:{steps:[{time:`current`,content:`En cours`},{time:`current`,state:`success`,content:`En cours, validée`},{time:`current`,state:`pending`,content:`En cours, en attente`},{time:`current`,state:`error`,content:`En cours, en erreur`}]}},J={args:{steps:[{time:`passed`,content:`Passée`},{time:`passed`,state:`success`,content:`Validée`},{time:`passed`,state:`pending`,content:`Passée, en attente`},{time:`passed`,state:`error`,content:`Passée, en erreur`}]}},Y={args:{steps:[{time:`passed`,icon:u,content:`Brouillon enregistré`},{time:`current`,icon:g,content:`Invitation envoyée`},{time:`future`,icon:y,content:`Avis reçu`}]}},X={args:{steps:[{time:`passed`,state:`success`,content:(0,W.jsxs)(W.Fragment,{children:[(0,W.jsx)(`strong`,{children:`Publiée`}),(0,W.jsx)(`span`,{children:`Le 24 juin 2028`})]})},{time:`current`,state:`error`,content:(0,W.jsxs)(W.Fragment,{children:[(0,W.jsx)(`strong`,{children:`Expirée`}),(0,W.jsx)(p,{variant:d.ERROR,title:`Informations`,description:`L’enseignant n’a pas préréservé l’offre avant la date limite de réservation fixée au 18/04/2024.`,actions:[{label:`Modifier la date limite de réservation`,href:`#`,type:`link`}]})]})},{time:`future`,content:`Préréservée`},{time:`future`,content:`Réservée`},{time:`future`,content:`Terminée`}]}},Z={args:{reversed:!0,steps:[{time:`current`,content:`Offre en cours de validation`},{time:`passed`,content:`Offre créée`},{time:`passed`,state:`success`,content:`Compte créé`}]}},Q=[`Default`,`CurrentStates`,`PassedStates`,`WithIcons`,`WithRichContent`,`Reversed`],K.parameters={...K.parameters,docs:{...K.parameters?.docs,source:{originalSource:`{
  args: {
    steps: [{
      time: 'passed',
      state: 'success',
      content: 'Compte créé'
    }, {
      time: 'passed',
      content: 'Offre créée'
    }, {
      time: 'current',
      content: 'Offre en cours de validation'
    }, {
      time: 'future',
      content: 'Offre validée'
    }]
  }
}`,...K.parameters?.docs?.source}}},q.parameters={...q.parameters,docs:{...q.parameters?.docs,source:{originalSource:`{
  args: {
    steps: [{
      time: 'current',
      content: 'En cours'
    }, {
      time: 'current',
      state: 'success',
      content: 'En cours, validée'
    }, {
      time: 'current',
      state: 'pending',
      content: 'En cours, en attente'
    }, {
      time: 'current',
      state: 'error',
      content: 'En cours, en erreur'
    }]
  }
}`,...q.parameters?.docs?.source}}},J.parameters={...J.parameters,docs:{...J.parameters?.docs,source:{originalSource:`{
  args: {
    steps: [{
      time: 'passed',
      content: 'Passée'
    }, {
      time: 'passed',
      state: 'success',
      content: 'Validée'
    }, {
      time: 'passed',
      state: 'pending',
      content: 'Passée, en attente'
    }, {
      time: 'passed',
      state: 'error',
      content: 'Passée, en erreur'
    }]
  }
}`,...J.parameters?.docs?.source}}},Y.parameters={...Y.parameters,docs:{...Y.parameters?.docs,source:{originalSource:`{
  args: {
    steps: [{
      time: 'passed',
      icon: fullEditIcon,
      content: 'Brouillon enregistré'
    }, {
      time: 'current',
      icon: fullMailIcon,
      content: 'Invitation envoyée'
    }, {
      time: 'future',
      icon: fullStarIcon,
      content: 'Avis reçu'
    }]
  }
}`,...Y.parameters?.docs?.source}}},X.parameters={...X.parameters,docs:{...X.parameters?.docs,source:{originalSource:`{
  args: {
    steps: [{
      time: 'passed',
      state: 'success',
      content: <>
            <strong>Publiée</strong>
            <span>Le 24 juin 2028</span>
          </>
    }, {
      time: 'current',
      state: 'error',
      content: <>
            <strong>Expirée</strong>
            <Banner variant={BannerVariants.ERROR} title="Informations" description="L’enseignant n’a pas préréservé l’offre avant la date limite de réservation fixée au 18/04/2024." actions={[{
          label: 'Modifier la date limite de réservation',
          href: '#',
          type: 'link'
        }]} />
          </>
    }, {
      time: 'future',
      content: 'Préréservée'
    }, {
      time: 'future',
      content: 'Réservée'
    }, {
      time: 'future',
      content: 'Terminée'
    }]
  }
}`,...X.parameters?.docs?.source}}},Z.parameters={...Z.parameters,docs:{...Z.parameters?.docs,source:{originalSource:`{
  args: {
    reversed: true,
    steps: [{
      time: 'current',
      content: 'Offre en cours de validation'
    }, {
      time: 'passed',
      content: 'Offre créée'
    }, {
      time: 'passed',
      state: 'success',
      content: 'Compte créé'
    }]
  }
}`,...Z.parameters?.docs?.source}}}})))()}$();export{q as CurrentStates,K as Default,J as PassedStates,Z as Reversed,Y as WithIcons,X as WithRichContent,Q as __namedExportsOrder,G as default};