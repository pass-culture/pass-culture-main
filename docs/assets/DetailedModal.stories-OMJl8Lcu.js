import{n}from"./rolldown-runtime-Dxh6kD9_.js";import{f}from"./iframe-DWb6e-f0.js";import{t}from"./jsx-runtime-CKGfaFLx.js";import{c,n as i,o,r,t as s}from"./Button-Cc_YVfs_.js";import{n as a,t as l}from"./TextInput-WYACu9zm.js";import{r as u,t as d}from"./dist-CT4MFCrw.js";import{n as e,t as p}from"./DetailedModal-Cf_vYLpk.js";import{n as m,t as h}from"./full-back-CdnYsWaw.js";var g,_,v,y,b,x,S,C,w,T,E,D,O,k,A,j;function M(){return(M=n((()=>{g=f(),u(),i(),c(),m(),e(),a(),_=t(),v=n=>{let[f,t]=g.useState(!1);return _.jsxs(`div`,{style:{minHeight:`240px`},children:[_.jsx(s,{variant:o.PRIMARY,label:`Ouvrir la modal`,onClick:()=>t(!0)}),_.jsx(p,{...n,isOpen:f,onClose:()=>t(!1)})]})},y={title:`@/design-system/DetailedModal`,component:p,args:{isOpen:!0,onClose:()=>{},title:`Titre très très très loong Titre très très très loongTitre très très très loong`,description:`Ceci est une description qui peut être assez longue en fonction du contenu de la page. Il n’y a pas de limites en termes de nombre de lignes…`,onGoBack:()=>{},primaryAction:_.jsx(s,{variant:o.PRIMARY,label:`Primary`}),secondaryAction:_.jsx(s,{variant:o.SECONDARY,color:r.NEUTRAL,label:`Secondary`}),tertiaryAction:_.jsx(s,{variant:o.TERTIARY,color:r.NEUTRAL,label:`Tertiary`}),footerMessage:`Message précisant le bouton`,children:_.jsx(`form`,{onSubmit:n=>n.preventDefault(),children:_.jsxs(`div`,{style:{display:`grid`,gap:`12px`},children:[_.jsx(l,{label:`Nom de l’offre`,name:`name`}),_.jsx(`span`,{children:`Lorem ipsum dolor sit amet consectetur adipisicing elit. Repellendus ut quo velit soluta esse est omnis, laudantium sapiente sint molestiae illum, autem magni! Reiciendis exercitationem inventore praesentium sunt ut recusandae? Lorem ipsum dolor sit amet consectetur adipisicing elit. Repellendus ut quo velit soluta esse est omnis, laudantium sapiente sint molestiae illum, autem magni! Reiciendis exercitationem inventore praesentium sunt ut recusandae? Lorem ipsum dolor sit amet consectetur adipisicing elit. Repellendus ut quo velit soluta esse est omnis, laudantium sapiente sint molestiae illum, autem magni! Reiciendis exercitationem inventore praesentium sunt ut recusandae?`})]})})}},b={args:{goBackButtonAriaLabel:``,isFooterFixed:!1},render:n=>_.jsx(v,{...n})},x={args:{onGoBack:void 0}},S={args:{description:`Ceci est une description qui peut être assez longue en fonction du contenu de la page. Il n’y a pas de limites en termes de nombre de lignes. Ceci est une description qui peut être assez longue en fonction du contenu de la page. Il n’y a pas de limites en termes de nombre de lignes. Ceci est une description qui peut être assez longue en fonction du contenu de la page. Il n’y a pas de limites en termes de nombre de lignes. mottresssssloooooongsansespacespourtesterlewrappingresponsivemottresssssloooooongsansespacespourtesterlewrappingresponsive.`,isFooterFixed:!1}},C={args:{primaryAction:_.jsx(s,{variant:o.PRIMARY,label:`Primary`,isLoading:!0}),secondaryAction:_.jsx(s,{variant:o.SECONDARY,color:r.NEUTRAL,label:`Secondary`,disabled:!0})}},w={args:{isFooterFixed:!0,children:_.jsx(`div`,{style:{display:`grid`,gap:`12px`},children:Array.from({length:20}).map((n,f)=>{let t=f+1;return _.jsxs(`p`,{children:[`Ligne de contenu `,t]},`content-line-${t}`)})})}},T={decorators:[d],args:{tertiaryAction:_.jsx(s,{as:`router-link`,to:`/offres`,variant:o.TERTIARY,color:r.NEUTRAL,label:`Voir les offres`,icon:h}),secondaryAction:_.jsx(s,{variant:o.SECONDARY,color:r.NEUTRAL,label:`Secondary`,icon:h}),primaryAction:_.jsx(s,{variant:o.PRIMARY,label:`Primary`})}},E={args:{loadingState:{label:`Chargement en cours…`},children:_.jsx(`div`,{})},render:n=>_.jsx(v,{...n})},D={args:{primaryAction:_.jsx(s,{variant:o.PRIMARY,label:`Primary`}),secondaryAction:void 0,tertiaryAction:void 0,footerMessage:void 0}},O=[{title:`Étape 1 - Informations générales`,description:`Renseignez les informations de base de votre offre.`,content:_.jsx(l,{label:`Nom de l'offre`,name:`name`})},{title:`Étape 2 - Détails`,description:`Ajoutez les détails complémentaires.`,content:_.jsx(l,{label:`Description`,name:`description`})},{title:`Étape 3 - Confirmation`,description:`Vérifiez et confirmez les informations saisies.`,content:_.jsx(`p`,{children:`Tout est correct ? Cliquez sur "Terminer" pour valider.`})}],k=()=>{let[n,f]=g.useState(!1),[t,c]=g.useState(0),i=t===O.length-1,a=t===0,l=O[t],u=()=>{f(!1),c(0)};return _.jsxs(`div`,{style:{minHeight:`240px`},children:[_.jsx(s,{variant:o.PRIMARY,label:`Ouvrir la modal`,onClick:()=>f(!0)}),_.jsx(p,{isOpen:n,onClose:u,title:l.title,description:l.description,onGoBack:a?void 0:()=>c(n=>n-1),primaryAction:_.jsx(s,{variant:o.PRIMARY,label:i?`Terminer`:`Suivant`,onClick:i?u:()=>c(n=>n+1)}),secondaryAction:_.jsx(s,{variant:o.SECONDARY,color:r.NEUTRAL,label:`Annuler`,onClick:u}),footerMessage:`Étape ${t+1} sur ${O.length}`,children:_.jsx(`form`,{onSubmit:n=>n.preventDefault(),children:_.jsx(`div`,{style:{display:`grid`,gap:`12px`},children:l.content})})})]})},A={render:()=>_.jsx(k,{})},j=[`Default`,`WithoutGoBack`,`WithLongDescription`,`WithLoadingActions`,`WithFixedFooter`,`WithLinkAndIconActions`,`LoadingVariant`,`WithSingleAction`,`WithStepNavigation`],b.parameters={...b.parameters,docs:{...b.parameters?.docs,source:{originalSource:`{
  args: {
    goBackButtonAriaLabel: '',
    isFooterFixed: false
  },
  render: args => <DetailedModalWithOpenButton {...args} />
}`,...b.parameters?.docs?.source}}},x.parameters={...x.parameters,docs:{...x.parameters?.docs,source:{originalSource:`{
  args: {
    onGoBack: undefined
  }
}`,...x.parameters?.docs?.source}}},S.parameters={...S.parameters,docs:{...S.parameters?.docs,source:{originalSource:`{
  args: {
    description: 'Ceci est une description qui peut être assez longue en fonction du contenu de la page. Il n’y a pas de limites en termes de nombre de lignes. Ceci est une description qui peut être assez longue en fonction du contenu de la page. Il n’y a pas de limites en termes de nombre de lignes. Ceci est une description qui peut être assez longue en fonction du contenu de la page. Il n’y a pas de limites en termes de nombre de lignes. mottresssssloooooongsansespacespourtesterlewrappingresponsivemottresssssloooooongsansespacespourtesterlewrappingresponsive.',
    isFooterFixed: false
  }
}`,...S.parameters?.docs?.source}}},C.parameters={...C.parameters,docs:{...C.parameters?.docs,source:{originalSource:`{
  args: {
    primaryAction: <Button variant={ButtonVariant.PRIMARY} label="Primary" isLoading />,
    secondaryAction: <Button variant={ButtonVariant.SECONDARY} color={ButtonColor.NEUTRAL} label="Secondary" disabled />
  }
}`,...C.parameters?.docs?.source}}},w.parameters={...w.parameters,docs:{...w.parameters?.docs,source:{originalSource:`{
  args: {
    isFooterFixed: true,
    children: <div style={{
      display: 'grid',
      gap: '12px'
    }}>
        {Array.from({
        length: 20
      }).map((_, index) => {
        const lineNumber = index + 1;
        return <p key={\`content-line-\${lineNumber}\`}>
              Ligne de contenu {lineNumber}
            </p>;
      })}
      </div>
  }
}`,...w.parameters?.docs?.source}}},T.parameters={...T.parameters,docs:{...T.parameters?.docs,source:{originalSource:`{
  decorators: [withRouter],
  args: {
    tertiaryAction: <Button as="router-link" to="/offres" variant={ButtonVariant.TERTIARY} color={ButtonColor.NEUTRAL} label="Voir les offres" icon={fullBackIcon} />,
    secondaryAction: <Button variant={ButtonVariant.SECONDARY} color={ButtonColor.NEUTRAL} label="Secondary" icon={fullBackIcon} />,
    primaryAction: <Button variant={ButtonVariant.PRIMARY} label="Primary" />
  }
}`,...T.parameters?.docs?.source}}},E.parameters={...E.parameters,docs:{...E.parameters?.docs,source:{originalSource:`{
  args: {
    loadingState: {
      label: 'Chargement en cours…'
    },
    children: <div />
  },
  render: args => <DetailedModalWithOpenButton {...args} />
}`,...E.parameters?.docs?.source}}},D.parameters={...D.parameters,docs:{...D.parameters?.docs,source:{originalSource:`{
  args: {
    primaryAction: <Button variant={ButtonVariant.PRIMARY} label="Primary" />,
    secondaryAction: undefined,
    tertiaryAction: undefined,
    footerMessage: undefined
  }
}`,...D.parameters?.docs?.source}}},A.parameters={...A.parameters,docs:{...A.parameters?.docs,source:{originalSource:`{
  render: () => <DetailedModalWithSteps />
}`,...A.parameters?.docs?.source}}}})))()}M();export{b as Default,E as LoadingVariant,w as WithFixedFooter,T as WithLinkAndIconActions,C as WithLoadingActions,S as WithLongDescription,D as WithSingleAction,A as WithStepNavigation,x as WithoutGoBack,j as __namedExportsOrder,y as default};