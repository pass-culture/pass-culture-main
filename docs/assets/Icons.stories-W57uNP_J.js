import{n}from"./rolldown-runtime-Dxh6kD9_.js";import{f}from"./iframe-DL2XSUU1.js";import{t}from"./jsx-runtime-CKGfaFLx.js";import{n as l,t as s}from"./SvgIcon-8trsPR78.js";import{n as a,t as o}from"./TextInput-C4O1_jWS.js";import{i,n as c,r,t as u}from"./iconsList-BXkE4Z3O.js";import{n as d,t as e}from"./stroke-search-ByfTDnlQ.js";var p,m,h,g,_;function v(){return(v=n((()=>{p=`_title_1490c_1`,m=`_container_1490c_28`,h=`_name_1490c_41`,g=`_icon_1490c_7`,_={title:p,"icon-stories":`_icon-stories_1490c_7`,"icon-list":`_icon-list_1490c_13`,"search-input-container":`_search-input-container_1490c_21`,container:m,name:h,"name-container":`_name-container_1490c_44`,"copy-to-clipboard":`_copy-to-clipboard_1490c_48`,"icon-container":`_icon-container_1490c_51`,"copy-to-clipboard-wrapper":`_copy-to-clipboard-wrapper_1490c_59`,icon:g}})))()}var y,b,x,S,C,w;function T(){return(T=n((()=>{y=f(),l(),e(),v(),c(),a(),b=t(),x=[{title:`Full icons`,icons:u},{title:`Stroke icons`,icons:i},{title:`Other icons`,icons:r}],S=()=>{let[n,f]=y.useState(``),t=async n=>{n.persist();let f=n.currentTarget;await navigator.clipboard.writeText(f.getAttribute(`data-src`)??``),f.classList.add(_[`copy-to-clipboard`]);let t=setTimeout(()=>{f.classList.remove(_[`copy-to-clipboard`]),clearTimeout(t)},600)};return b.jsxs(`div`,{className:_[`icon-stories`],children:[b.jsx(`div`,{className:_[`search-input-container`],children:b.jsx(o,{name:`search`,label:`Rechercher une icon`,icon:d,onChange:n=>f(n.target.value),value:n})}),x.map(f=>{let l=f.icons.filter(f=>f.src.toLowerCase().includes(n.toLowerCase()));return l.length===0?null:b.jsxs(`div`,{children:[b.jsx(`h1`,{className:_.title,children:f.title}),b.jsx(`div`,{className:_[`icon-list`],children:l.map(n=>{let f=n.src.split(`/`),l=f[f.length-1].split(`.`)[0].replace(`full-`,``).replace(`stroke-`,``).replace(`shadow-`,``);return b.jsxs(`div`,{className:_.container,onClick:t,"data-src":n.src,children:[b.jsx(`div`,{className:_[`copy-to-clipboard-wrapper`],children:b.jsx(`span`,{children:`Copié !`})}),b.jsx(`div`,{className:_[`icon-container`],children:b.jsx(s,{src:n.src,alt:n.src,viewBox:n.viewBox,className:_.icon})}),b.jsx(`div`,{className:_[`name-container`],children:b.jsx(`span`,{className:_.name,children:l})})]},n.src)})})]},f.title)})]})},C={title:`@/icons/Icons`},w=[`Icons`],S.parameters={...S.parameters,docs:{...S.parameters?.docs,source:{originalSource:`() => {
  const [searchInput, setSearchInput] = useState('');
  const onClick = async (e: React.MouseEvent<HTMLDivElement>) => {
    e.persist();
    const target = e.currentTarget as Element;
    await navigator.clipboard.writeText(target.getAttribute('data-src') ?? '');
    target.classList.add(styles['copy-to-clipboard']);
    const timeoutId = setTimeout(() => {
      target.classList.remove(styles['copy-to-clipboard']);
      clearTimeout(timeoutId);
    }, 600);
  };
  return <div className={styles['icon-stories']}>
      <div className={styles['search-input-container']}>
        <TextInput name="search" label='Rechercher une icon' icon={strokeSearchIcon} onChange={event => setSearchInput(event.target.value)} value={searchInput} />
      </div>

      {iconsSections.map(section => {
      const filteredIcons = section.icons.filter(iconListItem => iconListItem.src.toLowerCase().includes(searchInput.toLowerCase()));
      if (filteredIcons.length === 0) {
        return null;
      }
      return <div key={section.title}>
            <h1 className={styles['title']}>{section.title}</h1>

            <div className={styles['icon-list']}>
              {filteredIcons.map(icon => {
            const fileNameParts = icon.src.split('/');
            const iconName = fileNameParts[fileNameParts.length - 1].split('.')[0].replace('full-', '').replace('stroke-', '').replace('shadow-', '');
            return <div key={icon.src} className={styles['container']} onClick={onClick} data-src={icon.src}>
                    <div className={styles['copy-to-clipboard-wrapper']}>
                      <span>
                        Copié !
                      </span>
                    </div>

                    <div className={styles['icon-container']}>
                      <SvgIcon src={icon.src} alt={icon.src} viewBox={icon.viewBox} className={styles['icon']} />
                    </div>

                    <div className={styles['name-container']}>
                      <span className={styles['name']}>{iconName}</span>
                    </div>
                  </div>;
          })}
            </div>
          </div>;
    })}
    </div>;
}`,...S.parameters?.docs?.source}}}})))()}T();export{S as Icons,w as __namedExportsOrder,C as default};