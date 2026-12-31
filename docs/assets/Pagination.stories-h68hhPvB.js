import{n}from"./rolldown-runtime-Dxh6kD9_.js";import{f}from"./iframe-DWb6e-f0.js";import{t}from"./jsx-runtime-CKGfaFLx.js";import{r,t as i}from"./dist-CT4MFCrw.js";import{n as a,t as o}from"./Pagination-Ca5tsinn.js";var s,c,l,u,d,e,p,m,h,g,_;function v(){return(v=n((()=>{r(),s=f(),a(),c=t(),l={title:`@/design-system/Pagination`,decorators:[i],component:o},u={args:{currentPage:1,pageCount:7}},d={args:{currentPage:7,pageCount:7}},e={args:{currentPage:1,pageCount:42}},p={args:{currentPage:42,pageCount:42}},m={args:{currentPage:13,pageCount:42}},h={args:{currentPage:13,pageCount:42,forceMobile:!0}},g={args:{currentPage:1,pageCount:8,forceMobile:!1},render:n=>{let[f,t]=s.useState(n.currentPage),[r,i]=s.useState(n.pageCount),[a,l]=s.useState(n.forceMobile),u=Number.isNaN(r)?n.pageCount:r;return c.jsxs(c.Fragment,{children:[`(You can click on any page)`,c.jsx(`br`,{}),c.jsx(`br`,{}),c.jsx(o,{currentPage:f,pageCount:u,onPageClick:n=>t(n),forceMobile:a}),c.jsx(`br`,{}),c.jsxs(`fieldset`,{children:[c.jsx(`legend`,{children:`DEMO SETTINGS :`}),c.jsxs(`div`,{children:[c.jsx(`label`,{htmlFor:`demo_pageCount`,children:`Page count :`}),` `,c.jsx(`input`,{id:`demo_pageCount`,type:`number`,min:`1`,onChange:n=>i(Number.parseInt(n.target.value)),value:r})]}),c.jsxs(`div`,{children:[c.jsx(`label`,{htmlFor:`demo_forceMobile`,children:`Force mobile view :`}),` `,c.jsx(`input`,{id:`demo_forceMobile`,type:`checkbox`,onChange:n=>l(n.target.checked),checked:a})]})]})]})}},_=[`FirstPage`,`LastPage`,`LotsOfPages`,`LotsOfPagesLast`,`LotsOfPagesMiddle`,`MobileViewForced`,`Playground`],u.parameters={...u.parameters,docs:{...u.parameters?.docs,source:{originalSource:`{
  args: {
    currentPage: 1,
    pageCount: 7
  }
}`,...u.parameters?.docs?.source}}},d.parameters={...d.parameters,docs:{...d.parameters?.docs,source:{originalSource:`{
  args: {
    currentPage: 7,
    pageCount: 7
  }
}`,...d.parameters?.docs?.source}}},e.parameters={...e.parameters,docs:{...e.parameters?.docs,source:{originalSource:`{
  args: {
    currentPage: 1,
    pageCount: 42
  }
}`,...e.parameters?.docs?.source}}},p.parameters={...p.parameters,docs:{...p.parameters?.docs,source:{originalSource:`{
  args: {
    currentPage: 42,
    pageCount: 42
  }
}`,...p.parameters?.docs?.source}}},m.parameters={...m.parameters,docs:{...m.parameters?.docs,source:{originalSource:`{
  args: {
    currentPage: 13,
    pageCount: 42
  }
}`,...m.parameters?.docs?.source}}},h.parameters={...h.parameters,docs:{...h.parameters?.docs,source:{originalSource:`{
  args: {
    currentPage: 13,
    pageCount: 42,
    forceMobile: true
  }
}`,...h.parameters?.docs?.source}}},g.parameters={...g.parameters,docs:{...g.parameters?.docs,source:{originalSource:`{
  args: {
    currentPage: 1,
    pageCount: 8,
    forceMobile: false
  },
  render: args => {
    const [currentPage, setCurrentPage] = useState(args.currentPage);
    const [pageCount, setPageCount] = useState(args.pageCount);
    const [forceMobile, setForceMobile] = useState(args.forceMobile);
    const safePageCount = Number.isNaN(pageCount) ? args.pageCount : pageCount;
    return <>
        (You can click on any page)
        <br />
        <br />
        <Pagination currentPage={currentPage} pageCount={safePageCount} onPageClick={page => setCurrentPage(page)} forceMobile={forceMobile} />
        
        <br />
        <fieldset>
          <legend>DEMO SETTINGS :</legend>

          <div>
            <label htmlFor="demo_pageCount">Page count :</label>{' '}
            <input id="demo_pageCount" type="number" min="1" onChange={e => setPageCount(Number.parseInt(e.target.value))} value={pageCount} />
          </div>

          <div>
            <label htmlFor='demo_forceMobile'>Force mobile view :</label>{' '}
            <input id="demo_forceMobile" type="checkbox" onChange={e => setForceMobile(e.target.checked)} checked={forceMobile} />
          </div>
          
        </fieldset>
      </>;
  }
}`,...g.parameters?.docs?.source}}}})))()}v();export{u as FirstPage,d as LastPage,e as LotsOfPages,p as LotsOfPagesLast,m as LotsOfPagesMiddle,h as MobileViewForced,g as Playground,_ as __namedExportsOrder,l as default};