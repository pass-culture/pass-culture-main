import{n}from"./rolldown-runtime-Dxh6kD9_.js";import{f}from"./iframe-Ba-w7o7Y.js";import{t}from"./jsx-runtime-CKGfaFLx.js";import{a,c,n as u,s}from"./index.esm-DvVPXp8Q.js";import{a as o,i,n as l,r,t as d}from"./index.esm-rcQJHfTf.js";import{n as e,t as p}from"./SelectAutocomplete-BfXKqDow.js";var m,h,g,_,v,y,b,x,S,C,w;function T(){return(T=n((()=>{i(),m=f(),a(),r(),e(),h=t(),g=({children:n})=>{let f=s({defaultValues:{departement:`05`},resolver:o(d().shape({departement:l().required(`Veuillez choisir un département dans la liste`)})),mode:`onTouched`});return h.jsx(u,{...f,children:n})},_=[{value:`01`,label:`Ain`,thumbUrl:`https://upload.wikimedia.org/wikipedia/commons/thumb/2/21/Arbre_%C3%A0.jpg/640px-Arbre_%C3%A0.jpg`},{value:`02`,label:`Aisne`},{value:`03`,label:`Allier`,thumbUrl:`https://upload.wikimedia.org/wikipedia/commons/thumb/2/21/Arbre_%C3%A0.jpg/640px-Arbre_%C3%A0.jpg`},{value:`04`,label:`Alpes-de-Haute-Provence test de libellé très long`,thumbUrl:`https://upload.wikimedia.org/wikipedia/commons/thumb/2/21/Arbre_%C3%A0.jpg/640px-Arbre_%C3%A0.jpg`},{value:`05`,label:`Hautes-Alpes`,thumbUrl:`https://upload.wikimedia.org/wikipedia/commons/thumb/2/21/Arbre_%C3%A0.jpg/640px-Arbre_%C3%A0.jpg`},{value:`06`,label:`Alpes-Maritimes`,thumbUrl:`https://upload.wikimedia.org/wikipedia/commons/thumb/2/21/Arbre_%C3%A0.jpg/640px-Arbre_%C3%A0.jpg`},{value:`07`,label:`Ardèche`,thumbUrl:`https://upload.wikimedia.org/wikipedia/commons/thumb/2/21/Arbre_%C3%A0.jpg/640px-Arbre_%C3%A0.jpg`},{value:`08`,label:`Ardennes`,thumbUrl:`https://upload.wikimedia.org/wikipedia/commons/thumb/2/21/Arbre_%C3%A0.jpg/640px-Arbre_%C3%A0.jpg`},{value:`09`,label:`Ariège`,thumbUrl:`https://upload.wikimedia.org/wikipedia/commons/thumb/2/21/Arbre_%C3%A0.jpg/640px-Arbre_%C3%A0.jpg`},{value:`10`,label:`Aube`,thumbUrl:`https://upload.wikimedia.org/wikipedia/commons/thumb/2/21/Arbre_%C3%A0.jpg/640px-Arbre_%C3%A0.jpg`},{value:`11`,label:`Aude`,thumbUrl:`https://upload.wikimedia.org/wikipedia/commons/thumb/2/21/Arbre_%C3%A0.jpg/640px-Arbre_%C3%A0.jpg`},{value:`12`,label:`Aveyron`,thumbUrl:`https://upload.wikimedia.org/wikipedia/commons/thumb/2/21/Arbre_%C3%A0.jpg/640px-Arbre_%C3%A0.jpg`},{value:`13`,label:`Bouches-du-Rhône`,thumbUrl:`https://upload.wikimedia.org/wikipedia/commons/thumb/2/21/Arbre_%C3%A0.jpg/640px-Arbre_%C3%A0.jpg`},{value:`14`,label:`Calvados`,thumbUrl:`https://upload.wikimedia.org/wikipedia/commons/thumb/2/21/Arbre_%C3%A0.jpg/640px-Arbre_%C3%A0.jpg`},{value:`15`,label:`Cantal`,thumbUrl:`https://upload.wikimedia.org/wikipedia/commons/thumb/2/21/Arbre_%C3%A0.jpg/640px-Arbre_%C3%A0.jpg`}],v={title:`@/ui-kit/forms/SelectAutocomplete`,component:p},y={wrapper:{color:`#666`,fontSize:`0.8rem`,padding:`0 1rem`,backgroundColor:`#f5f5f5`,borderRadius:`0.2rem`,border:`thin solid #e1e1e1`,minHeight:`45px`,marginBottom:`1rem`,display:`flex`,alignItems:`center`},pre:{display:`inline-block`,padding:`0.5rem`}},b={args:{name:`departement`,label:`Département`,options:_,required:!1,shouldResetOnOpen:!0}},x={args:{name:`departement`,label:`Département`,options:_,required:!1,shouldResetOnOpen:!1,value:`05`}},S={render:()=>{let[n,f]=m.useState(``);return h.jsxs(h.Fragment,{children:[h.jsxs(`div`,{style:y.wrapper,children:[`Search text value: `,h.jsx(`pre`,{style:y.pre,children:n})]}),h.jsx(p,{label:`Département`,name:`departement`,options:_,required:!1,onSearch:n=>f(n)})]})}},C={decorators:[n=>h.jsx(g,{children:h.jsx(n,{})})],render:()=>{let{register:n,watch:f,formState:{errors:t}}=c(),a=f(`departement`);return h.jsxs(h.Fragment,{children:[h.jsxs(`div`,{style:y.wrapper,children:[`Selected value in the form:`,` `,h.jsx(`pre`,{style:y.pre,children:a})]}),h.jsx(p,{label:`Département`,options:_,...n(`departement`),error:t.departement?.message})]})}},w=[`Default`,`NoResetOnOpen`,`WithOnsearchTrigger`,`WithinFormValidation`],b.parameters={...b.parameters,docs:{...b.parameters?.docs,source:{originalSource:`{
  args: {
    name: 'departement',
    label: 'Département',
    options,
    required: false,
    shouldResetOnOpen: true
  }
}`,...b.parameters?.docs?.source}}},x.parameters={...x.parameters,docs:{...x.parameters?.docs,source:{originalSource:`{
  args: {
    name: 'departement',
    label: 'Département',
    options,
    required: false,
    shouldResetOnOpen: false,
    value: '05'
  }
}`,...x.parameters?.docs?.source}}},S.parameters={...S.parameters,docs:{...S.parameters?.docs,source:{originalSource:`{
  render: () => {
    const [searchText, setSearchText] = useState('');
    return <>
        <div style={demoStyles['wrapper']}>
          Search text value: <pre style={demoStyles['pre']}>{searchText}</pre>
        </div>

        <SelectAutocomplete label="Département" name="departement" options={options} required={false} onSearch={text => setSearchText(text)} />
      </>;
  }
}`,...S.parameters?.docs?.source}}},C.parameters={...C.parameters,docs:{...C.parameters?.docs,source:{originalSource:`{
  decorators: [(Story: any) => <FormWrapper>
        <Story />
      </FormWrapper>],
  render: () => {
    const {
      register,
      watch,
      formState: {
        errors
      }
    } = useFormContext<WrapperFormValues>();
    const departement = watch('departement');
    return <>
        <div style={demoStyles['wrapper']}>
          Selected value in the form:{' '}
          <pre style={demoStyles['pre']}>{departement}</pre>
        </div>

        <SelectAutocomplete label="Département" options={options} {...register('departement')} error={errors.departement?.message} />
      </>;
  }
}`,...C.parameters?.docs?.source}}}})))()}T();export{b as Default,x as NoResetOnOpen,S as WithOnsearchTrigger,C as WithinFormValidation,w as __namedExportsOrder,v as default};