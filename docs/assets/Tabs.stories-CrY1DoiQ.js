import{a,n}from"./rolldown-runtime-Dxh6kD9_.js";import{f}from"./iframe-Ba-w7o7Y.js";import{t}from"./jsx-runtime-CKGfaFLx.js";import{t as i}from"./classnames-CNnCuON2.js";import{c,n as l,o,r,s,t as u}from"./Button-CxrhxLiI.js";import{r as d,t as e}from"./dist-C8R9pKhZ.js";import{n as p,t as m}from"./useFocus-CiVpAx6n.js";var h;function g(){return(g=n((()=>{h={"menu-list":`_menu-list_81aqc_1`}})))()}var _,v,y,b,x,S;function C(){return(C=n((()=>{_=a(i(),1),v=f(),p(),l(),c(),g(),y=t(),b=a=>`tab-${a}`,x=a=>`panel-${a}`,S=({navLabel:a,items:n,onClick:f,selectedKey:t,className:i})=>{let c=v.useRef({}),l=v.useRef(null);v.useEffect(()=>{m(l.current??c.current[t??``])},[t]);let d=(a,f)=>{let t=null;switch(a.key){case`ArrowRight`:t=(f+1)%n.length;break;case`ArrowLeft`:t=(f-1+n.length)%n.length;break;case`Home`:t=0;break;case`End`:t=n.length-1;break;default:return}a.preventDefault();let i=c.current[n[t].key];i?.focus(),i?.click()};return y.jsx(`div`,{children:y.jsx(`div`,{role:`tablist`,"aria-label":a,className:(0,_.default)(h[`menu-list`],i),children:n.map(({key:a,label:n,baseId:i,url:e,icon:p,iconAlt:m,iconColor:h},g)=>{let _=t===a,v=i??a,S={id:b(v),ref:n=>{c.current[a]=n,_&&(l.current=n)},role:`tab`,label:n,icon:p,iconAlt:m,iconColor:h,iconPosition:s.RIGHT,variant:o.TERTIARY,color:_?r.BRAND:r.NEUTRAL,onClick:()=>f?.(a),onKeyDown:a=>d(a,g),"aria-selected":_,"aria-controls":x(v),tabIndex:_?0:-1};return e?y.jsx(u,{as:`router-link`,to:e,...S},a):y.jsx(u,{as:`button`,...S},a)})})})};try{b.displayName=`getTabId`,b.__docgenInfo={description:``,displayName:`getTabId`,filePath:`/home/runner/work/pass-culture-main/pass-culture-main/pro/src/ui-kit/Tabs/Tabs.tsx`,methods:[],props:{},tags:{}}}catch{}try{x.displayName=`getPanelId`,x.__docgenInfo={description:``,displayName:`getPanelId`,filePath:`/home/runner/work/pass-culture-main/pass-culture-main/pro/src/ui-kit/Tabs/Tabs.tsx`,methods:[],props:{},tags:{}}}catch{}try{S.displayName=`Tabs`,S.__docgenInfo={description:"The Tabs component is used to render tabs following ARIA best practices.\nIt supports both navigation links and interactive buttons:\n - If a tab has a `url` property, it is rendered as a router link\n - If a tab has no `url`, it's purely for handling onClick events",displayName:`Tabs`,filePath:`/home/runner/work/pass-culture-main/pass-culture-main/pro/src/ui-kit/Tabs/Tabs.tsx`,methods:[],props:{navLabel:{defaultValue:null,declarations:[{fileName:`pro/src/ui-kit/Tabs/Tabs.tsx`,name:`TypeLiteral`}],description:`Navigation accessible name`,name:`navLabel`,required:!0,tags:{},type:{name:`string`}},selectedKey:{defaultValue:null,declarations:[{fileName:`pro/src/ui-kit/Tabs/Tabs.tsx`,name:`TypeLiteral`}],description:`The key of the selected link.`,name:`selectedKey`,required:!1,tags:{},type:{name:`string`}},className:{defaultValue:null,declarations:[{fileName:`pro/src/ui-kit/Tabs/Tabs.tsx`,name:`TypeLiteral`}],description:``,name:`className`,required:!1,tags:{},type:{name:`string`}},items:{defaultValue:null,declarations:[{fileName:`pro/src/ui-kit/Tabs/Tabs.tsx`,name:`TypeLiteral`}],description:`An array of tabs to be rendered.
Each tab can optionally include a URL for navigation.
If a URL is provided, the tab is rendered as a router link.`,name:`items`,required:!0,tags:{},type:{name:`TabItem<T>[]`}},onClick:{defaultValue:null,declarations:[{fileName:`pro/src/ui-kit/Tabs/Tabs.tsx`,name:`TypeLiteral`}],description:"The function called when a tab is clicked or selected.\nFor tabs with a `url`, it is called in addition to the navigation.",name:`onClick`,required:!1,tags:{},type:{name:`((selectedKey: T) => void)`}}},tags:{example:`// With navigation
<Tabs
  items={[{
    key: 'home',
    label: 'Home',
    url: '/home',
  }, {
    key: 'profile',
    label: 'Profile',
    url: '/profile',
  }]}
  selectedKey="home"
  navLabel="Navigation"
/>

// With buttons (no navigation)
<Tabs
  items={[{
    key: 'details',
    label: 'Details',
  }, {
    key: 'reviews',
    label: 'Reviews',
  }]}
  selectedKey="details"
  onClick={(key) => setActiveTab(key)}
  navLabel="Content tabs"
/>`}}}catch{}})))()}var w,T,E,D;function O(){return(O=n((()=>{d(),C(),w={title:`@/ui-kit/Tabs`,decorators:[e],component:S},T={args:{selectedKey:`individual`,items:[{label:`Offres individuelles`,url:`#`,key:`individual`},{label:`Offres collectives`,url:`#`,key:`collective`}],navLabel:`Navigation example`,onClick:a=>console.log(`Clicked: ${a}`)}},E={args:{selectedKey:`tab1`,items:[{key:`tab1`,label:`Tab 1`},{key:`tab2`,label:`Tab 2`}],navLabel:`Tabs example`,onClick:a=>console.log(`Clicked: ${a}`)}},D=[`NavLinksMode`,`TabMode`],T.parameters={...T.parameters,docs:{...T.parameters?.docs,source:{originalSource:`{
  args: {
    selectedKey: 'individual',
    items: [{
      label: 'Offres individuelles',
      url: '#',
      key: 'individual'
    }, {
      label: 'Offres collectives',
      url: '#',
      key: 'collective'
    }],
    navLabel: 'Navigation example',
    onClick: key => console.log(\`Clicked: \${key}\`)
  }
}`,...T.parameters?.docs?.source}}},E.parameters={...E.parameters,docs:{...E.parameters?.docs,source:{originalSource:`{
  args: {
    selectedKey: 'tab1',
    items: [{
      key: 'tab1',
      label: 'Tab 1'
    }, {
      key: 'tab2',
      label: 'Tab 2'
    }],
    navLabel: 'Tabs example',
    onClick: key => console.log(\`Clicked: \${key}\`)
  }
}`,...E.parameters?.docs?.source}}}})))()}O();export{T as NavLinksMode,E as TabMode,D as __namedExportsOrder,w as default};