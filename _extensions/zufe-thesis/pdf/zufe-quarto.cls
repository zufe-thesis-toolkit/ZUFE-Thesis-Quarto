% Zhejiang University of Finance & Economics
% This is file "zufe.cls".
% 
\NeedsTeXFormat{LaTeX2e}[1995/12/01]
% 上游基线见仓库 docs/docker.md。
\newcommand{\zufeTemplateVersion}{2.1.2}
\newcommand{\zufeTemplateName}{ZUFE-Thesis}
\ProvidesClass{zufe-quarto}
    [2026/11/20 v\zufeTemplateVersion\space ZUFE-Thesis Quarto class]

% 学位类型（本科 / 硕士 / 博士），三者互斥，默认为本科
\newif\ifzufeBachelor
\newif\ifzufeMaster
\newif\ifzufeDoctor
\newif\ifzufe@degreeselected
\newif\ifanony
\newif\ifzufe@provenance
\zufe@provenancetrue

% 判断是否有副标题，默认没有
\newif\ifhaveSubTitle\haveSubTitlefalse
% 有副标题则将值设为true，显示副标题
\newcommand{\have@SubTitle}{}
\newcommand{\haveSub}[1]{\haveSubTitletrue\renewcommand{\have@SubTitle}{#1}}

% 字号----------------------------------------------------------------
\DeclareRobustCommand{\chuhao}{\fontsize{42pt}{50.4pt}\selectfont}
\DeclareRobustCommand{\xiaochu}{\fontsize{36pt}{43.2pt}\selectfont}
\DeclareRobustCommand{\yihao}{\fontsize{26pt}{31.2pt}\selectfont}
\DeclareRobustCommand{\xiaoyi}{\fontsize{24pt}{28.8pt}\selectfont}
\DeclareRobustCommand{\erhao}{\fontsize{22pt}{26.4pt}\selectfont}
\DeclareRobustCommand{\xiaoer}{\fontsize{18pt}{21.6pt}\selectfont}
\DeclareRobustCommand{\sanhao}{\fontsize{16pt}{19.2pt}\selectfont}
\DeclareRobustCommand{\xiaosan}{\fontsize{15pt}{18pt}\selectfont}
\DeclareRobustCommand{\sihao}{\fontsize{14pt}{16.8pt}\selectfont}
\DeclareRobustCommand{\shisanbang}{\fontsize{13pt}{15.pt}\selectfont}
\DeclareRobustCommand{\xiaosi}{\fontsize{12pt}{14.4pt}\selectfont}
\DeclareRobustCommand{\wuhao}{\fontsize{10.5pt}{12.6pt}\selectfont}
\DeclareRobustCommand{\xiaowu}{\fontsize{9pt}{10.8pt}\selectfont}
\DeclareRobustCommand{\liuhao}{\fontsize{7.5pt}{9pt}\selectfont}
\DeclareRobustCommand{\xiaoliu}{\fontsize{6.5pt}{7.8pt}\selectfont}
\DeclareRobustCommand{\qihao}{\fontsize{5.5pt}{6.6pt}\selectfont}
\DeclareRobustCommand{\bahao}{\fontsize{5pt}{6pt}\selectfont}
% 字号----------------------------------------------------------------


\DeclareOption{bachelor}{\zufe@degreeselectedtrue\zufeBachelortrue\zufeMasterfalse\zufeDoctorfalse}
\DeclareOption{master}{\zufe@degreeselectedtrue\zufeMastertrue\zufeBachelorfalse\zufeDoctorfalse}
\DeclareOption{doctor}{\zufe@degreeselectedtrue\zufeDoctortrue\zufeBachelorfalse\zufeMasterfalse}
% 匿名版本同时关闭模板 provenance：默认元数据含 “ZUFE” 与
% “Zhejiang University of Finance and Economics”，会暴露学校信息
\DeclareOption{anony}{\anonytrue\zufe@provenancefalse}
\DeclareOption{noprovenance}{\zufe@provenancefalse}
\DeclareOption*{\PassOptionsToClass{\CurrentOption}{ctexbook}}

\ProcessOptions\relax

% 未显式指定学位类型时默认为本科
\ifzufe@degreeselected\else\zufeBachelortrue\fi


\LoadClass[UTF8,zihao=-4,oneside,openany,fontset=none]{ctexbook}

% 在 geometry 计算版心前固定页眉高度，避免换用正式页眉后正文整体下移。
\RequirePackage[a4paper,left=2.5cm,right=2.5cm,top=3.5cm,bottom=2.5cm,
                headheight=20pt,headsep=5mm,footskip=5mm]{geometry}
\ifzufeBachelor\else
  \geometry{left=3cm,right=3cm,top=3cm,bottom=2cm}
\fi
\RequirePackage{xeCJK}
\RequirePackage{titletoc}
  % \RequirePackage{fontspec}
\RequirePackage{setspace}
\RequirePackage{graphicx}
\RequirePackage{fancyhdr}
\RequirePackage{pdfpages}
\RequirePackage{booktabs}
\RequirePackage{multirow}
\RequirePackage{caption}
\RequirePackage{tikz}
\RequirePackage{etoolbox}
\RequirePackage{hyperref}
\RequirePackage{xcolor}
\RequirePackage{array}
\RequirePackage{amsmath}
\RequirePackage{amssymb}
\ifzufeBachelor\else
  \RequirePackage{perpage}
  \counterwithout*{footnote}{chapter}
  \MakePerPage{footnote}
  % The locked SimSun contains ①–⑩. Draw larger numbers with the same digits.
  \xeCJKDeclareCharClass{CJK}{"2460 -> "2469}
  \DeclareRobustCommand{\zufeCircledNumber}[1]{%
    \tikz[baseline=(digit.base)]\node[draw,circle,inner sep=.1ex,line width=.3pt](digit){#1};}
  \renewcommand{\thefootnote}{\ifcase\value{footnote}\or ①\or ②\or ③\or ④\or ⑤\or ⑥\or ⑦\or ⑧\or ⑨\or ⑩\else\zufeCircledNumber{\arabic{footnote}}\fi}
  \AtBeginDocument{%
    \pretocmd{\@makefntext}{\linespread{1}\zihao{5}\songti}{}{}%
    \everydisplay\expandafter{\the\everydisplay
      \abovedisplayskip=6bp \belowdisplayskip=6bp
      \abovedisplayshortskip=6bp \belowdisplayshortskip=6bp}}
\fi

\hypersetup{
  hypertexnames=false,
}

\newcommand{\zufeTemplateSignature}{ZUFE-Thesis LaTeX Template v\zufeTemplateVersion}

\AtBeginDocument{%
  \ifzufe@provenance
    \special{pdf:docinfo <<
      /Creator (\zufeTemplateSignature)
      /Producer (\zufeTemplateName)
      /Subject (Generated with the ZUFE-Thesis LaTeX template)
      /Keywords (ZUFE-Thesis, ZUFE, LaTeX thesis template, Zhejiang University of Finance and Economics)
    >>}%
    \hypersetup{
      pdfcreator={\zufeTemplateSignature},
      pdfproducer={\zufeTemplateName},
      pdfsubject={Generated with the ZUFE-Thesis LaTeX template},
      pdfkeywords={ZUFE-Thesis, ZUFE, LaTeX thesis template, Zhejiang University of Finance and Economics}
    }%
  \fi
}

\RequirePackage[
  backend=biber,
  style=gb7714-2015,
  gbalign=gb7714-2015,
  gbnamefmt=lowercase,
  gbpub=false,
  doi=false,
  url=false,
  eprint=false,
  isbn=false,
]{biblatex}

% 研究生撰写规定（十五）J：英文姓名用逗号和带点缩写，期刊名用斜体。
\ifzufeBachelor\else
  \AtEveryBibitem{\iffieldequalstr{userd}{english}{%
    \def\gbcaselocalset{\renewrobustcmd*{\bibinitperiod}{\adddot}%
      \renewcommand*{\revsdnamepunct}{\addcomma}}}{}}
  \DeclareFieldFormat{journaltitle}{\iffieldequalstr{userd}{english}{\mkbibemph{#1}}{#1}\isdot}
\fi


% 扩展资源中的原版文件优先；没有文件时仅查找同名系统字形。
\newcommand{\zufe@font}[3]{%
  \IfFileExists{zufe-quarto-assets/fonts/#2}
    {\def#1{zufe-quarto-assets/fonts/#2}}
    {\def#1{#3}}%
}
\IfFileExists{zufe-quarto-assets/fonts/simsun.ttf}
  {\zufe@font\zufe@song{simsun.ttf}{SimSun}}
  {\zufe@font\zufe@song{simsun.ttc}{SimSun}}
\zufe@font\zufe@hei{simhei.ttf}{SimHei}
\zufe@font\zufe@kai{simkai.ttf}{KaiTi}
\zufe@font\zufe@fang{simfang.ttf}{FangSong}
\zufe@font\zufe@li{simli.ttf}{LiSu}
\zufe@font\zufe@times{times.ttf}{TimesNewRomanPSMT}
\zufe@font\zufe@timesbold{timesbd.ttf}{TimesNewRomanPS-BoldMT}
\zufe@font\zufe@timesitalic{timesi.ttf}{TimesNewRomanPS-ItalicMT}
\zufe@font\zufe@timesbolditalic{timesbi.ttf}{TimesNewRomanPS-BoldItalicMT}

\newcommand{\zufe@CJKfamily}[2]{%
  \setCJKfamilyfont{#1}[IgnoreFontspecFile,NFSSFamily=zufe#1,AutoFakeBold,AutoFakeSlant]{#2}%
  \expandafter\providecommand\csname#1\endcsname{}%
  \expandafter\renewcommand\csname#1\endcsname{\CJKfamily{#1}}%
}
\zufe@CJKfamily{songti}{\zufe@song}
\zufe@CJKfamily{heiti}{\zufe@hei}
\zufe@CJKfamily{kaishu}{\zufe@kai}
\zufe@CJKfamily{fangsong}{\zufe@fang}
\zufe@CJKfamily{lishu}{\zufe@li}
\setCJKmainfont[IgnoreFontspecFile,NFSSFamily=zufecjkmain,AutoFakeBold,AutoFakeSlant]{\zufe@song}
\setCJKsansfont[IgnoreFontspecFile,NFSSFamily=zufecjksans,AutoFakeBold,AutoFakeSlant]{\zufe@hei}
\setCJKmonofont[IgnoreFontspecFile,NFSSFamily=zufecjkmono,AutoFakeBold,AutoFakeSlant]{\zufe@fang}
\providecommand{\mystsong}{}\renewcommand{\mystsong}{\songti}
\providecommand{\mystkaiti}{}\renewcommand{\mystkaiti}{\kaishu}
\providecommand{\xihei}{}\renewcommand{\xihei}{\heiti}
\setmainfont[IgnoreFontspecFile,NFSSFamily=zufemain,
  BoldFont={\zufe@timesbold}, ItalicFont={\zufe@timesitalic},
  BoldItalicFont={\zufe@timesbolditalic}]{\zufe@times}
% TeX 原生 LM 定义保留光学字号、斜体、倾斜与小型大写字形。
\renewcommand{\sfdefault}{lmss}
\renewcommand{\ttdefault}{lmtt}
\tracinglostchars=3

\pdfstringdefDisableCommands{%
  \def\textcolor#1#2{#2}%
  \def\underline#1{#1}%
  \def\ziju#1{}%
  \def\mystsong{}%
  \def\mystkaiti{}%
  \def\xihei{}%
  \def\lishu{}%
}

\newcommand{\schoolName}{浙江财经大学}
\newcommand{\schoolNameEN}{ZHEJIANG UNIVERSITY OF FINANCE AND ECONOMICS}
\newcommand{\schoolCode}{11482}
% 匿名（盲审）版本：凡是能识别出学校的信息都替换为占位符。
% 个人信息的隐藏由各封面自行处理（姓名、学号、导师、学院、专业、班级）。
\ifanony
  \renewcommand{\schoolName}{XX大学}
  \renewcommand{\schoolNameEN}{XX UNIVERSITY}
  \renewcommand{\schoolCode}{XXXXX}
\fi

% 学位类型对应的资源目录与称谓
\newcommand{\zufeDegreeDir}{bachelor}
\newcommand{\zufeDegreeName}{本科}
\newcommand{\zufeThesisLabelEN}{}
\ifzufeMaster
  \renewcommand{\zufeDegreeDir}{master}
  \renewcommand{\zufeDegreeName}{硕士}
  \renewcommand{\zufeThesisLabelEN}{MASTER\ DISSERTATION}
\fi
\ifzufeDoctor
  \renewcommand{\zufeDegreeDir}{doctor}
  \renewcommand{\zufeDegreeName}{博士}
  \renewcommand{\zufeThesisLabelEN}{DOCTOR\ DISSERTATION}
\fi

% 学位类型对应的图片资源目录
\newcommand{\zufeLogoDir}{zufe-quarto-assets/InitFile/bachelor}
\ifzufeMaster\renewcommand{\zufeLogoDir}{zufe-quarto-assets/InitFile/master}\fi
\ifzufeDoctor\renewcommand{\zufeLogoDir}{zufe-quarto-assets/InitFile/doctor}\fi

% 本科封面使用「校徽+校名」合并图
\newcommand{\schoolLogoPath}{\zufeLogoDir/schoolLogo.png}
% 硕士/博士封面使用独立的校徽与校名书法图
\newcommand{\schoolEmblemPath}{\zufeLogoDir/emblem.png}
\newcommand{\schoolNameImagePath}{\zufeLogoDir/schoolName.png}
% 匿名时是否显示校名书法图
\newif\ifzufeShowNameImage
\zufeShowNameImagetrue

\ifzufeBachelor
  \renewcommand{\schoolEmblemPath}{\schoolLogoPath}
\fi
\ifanony
  \ifzufeBachelor
    \renewcommand{\schoolLogoPath}{\zufeLogoDir/anonyLogo.png}
    \renewcommand{\schoolEmblemPath}{\schoolLogoPath}
  \else
    \renewcommand{\schoolEmblemPath}{\zufeLogoDir/anonyEmblem.png}
    \zufeShowNameImagefalse
  \fi
\fi

% 封面字段下划线（本科、硕士、博士封面共用）
\newcommand\dunderline[3][-1pt]{{%
  \setbox0=\hbox{#3}
  \ooalign{\copy0\cr\rule[\dimexpr#1-#2\relax]{\wd0}{#2}}}}

% 学位论文封面字段：黑体标签 + 楷体下划线取值（硕士/博士封面共用）
\newcommand{\zufeCoverField}[2]{%
  \makebox[26mm][l]{\xihei\bfseries\zihao{3}#1}%
  \underline{\parbox[b]{84mm}{\centering\mystkaiti\zihao{3}#2}}%
}

% 论文题目一栏：封面题目统一走多行版本，
% 使题目自动换行与用 \\ 手动断行走同一个行距，便于按版面手动选择断点。
\newcommand{\zufeCoverTitleField}[2]{%
  \zufeCoverMultiField{#1}{#2}%
}

% 封面题目的行距：原为 3 号字行距 25.05pt，这里压到近一半的 14pt。
% 主标题无论自动换行还是用 \\ 手动断行，走的都是这个行距，二者一致，
% 便于按版面手动选断点；再小（如 12.5pt）则末行深度不足，下划线会切到字脚。
\newlength{\zufe@titlebaseline}
\setlength{\zufe@titlebaseline}{14pt}

% 多行封面字段：取值可换行，标签相对整个取值块垂直居中，下划线贴末行文字。
% 下划线交给 \underline 处理——它与 \zufeCoverField 用的是同一条规则，
% 于是两类字段的下划线到文字距离一致（实测单行 0.63mm、多行 0.76mm）。
% 早期版本自己用 \rule 画线，并为多行补了 2pt 余量，结果题目栏的下划线比其它字段
% 低 2.29mm，单行题目时尤其明显；改用 \underline 后该差异消失。
\newbox\zufe@coverfieldbox
\newbox\zufe@coverlabelbox

% 标签基线的附加偏移。\underline 会在取值块下方额外占一条线的高度，
% 使取值块整体视觉重心偏下；若只按两盒子中心差抬高标签，题目栏的
% 「标签相对取值」会比普通字段低约 1.7mm（普通字段实测 -0.30mm，题目栏 -1.99mm）。
% 这里再从抬高量中减去 4.5pt，把两者的相对位置拉平（实测 -0.25mm）。
\newlength{\zufe@coverlabelshift}
\setlength{\zufe@coverlabelshift}{4.5pt}

\newcommand{\zufeCoverMultiField}[2]{%
  % 先量取值块尺寸，用于计算标签的抬高量
  \setbox\zufe@coverfieldbox=\hbox{\parbox[b]{84mm}{\centering
    \mystkaiti\fontsize{16.06pt}{\zufe@titlebaseline}\selectfont#2}}%
  \setbox\zufe@coverlabelbox=\hbox{\xihei\bfseries\zihao{3}#1}%
  % 抬高量按两盒子的垂直中心差计算，再减去 \zufe@coverlabelshift；
  % [0pt][0pt] 让标签不参与行高，字段行高始终由取值块决定
  \makebox[26mm][l]{\raisebox{\dimexpr 0.5\dimexpr\ht\zufe@coverfieldbox
    -\dp\zufe@coverfieldbox-\ht\zufe@coverlabelbox+\dp\zufe@coverlabelbox\relax
    -\zufe@coverlabelshift\relax}[0pt][0pt]%
    {\box\zufe@coverlabelbox}}%
  \underline{\parbox[b]{84mm}{\centering
    \mystkaiti\fontsize{16.06pt}{\zufe@titlebaseline}\selectfont#2}}%
}

% 封面字段内的副标题行：楷体小四，破折号前缀。
% 副标题统一使用两个破折号，与 Word 输出一致。
% 副标题与末行主标题的基线距离取 \zufe@titlebaseline，与主标题自身换行的行距一致：
% 先排副标题，再按「目标基线距 - 末行主标题深度 - 副标题行高」补足竖向间距。
\newbox\zufe@subtitlebox
\newcommand{\zufeCoverSubField}[1]{%
  \par
  \setbox\zufe@subtitlebox\hbox{\mystkaiti\zihao{-4}——#1}%
  \vspace{\dimexpr\zufe@titlebaseline-\prevdepth-\ht\zufe@subtitlebox\relax}%
  \centerline{\box\zufe@subtitlebox}%
}

\fancypagestyle{ZUFEThesis}{
  \fancyhf{}
  % 定义页眉、页码
  \ifzufeBachelor
    \ifnum\reportStyle=0
      \fancyhead[C]{\zihao{5}\ziju{0.08}\songti{\schoolName 本科生毕业论文（设计）}}
    \else
      \fancyhead[C]{\zihao{5}\ziju{0.08}\songti{\schoolName 本科生专业实践报告（专业实践{\reportStyle}）}}
    \fi
  \else
    \fancyhead[C]{\zihao{5}\ziju{0.08}\songti{\schoolName\zufeDegreeName 学位论文}}
  \fi
  \fancyfoot[C]{\songti\zihao{5} \thepage}
  % 页眉分割线稍微粗一些
  \renewcommand{\headrulewidth}{0.4pt}
}


\ctexset{chapter={
    name = {},
    number = {\arabic{chapter}},
    format = {\xihei \centering \zihao{3}},
    aftername = \hspace{9bp},
    pagestyle = ZUFEThesis,
    beforeskip = 32bp,
    afterskip = 32bp,
    fixskip = true,
  }
}

\ctexset{section={
    number = {\thechapter.\arabic{section}},
    format = {\xihei \raggedright \zihao{4}},
    aftername = \hspace{8bp},
    beforeskip = 20bp plus 1ex minus .2ex,
    afterskip = 18bp plus .2ex,
    fixskip = true,
  }
}

\ctexset{subsection={
    number = {\thechapter.\arabic{section}.\arabic{subsection}},
    format = {\xihei \raggedright \zihao{-4}},
    aftername = \hspace{7bp},
    beforeskip = 17bp plus 1ex minus .2ex,
    afterskip = 14bp plus .2ex,
    fixskip = true,
  }
}

% 五号页眉和小四正文；正文实际基线间距为 20 个 PDF 磅。
\newcommand{\zufeBodyFont}{\setstretch{1}\fontsize{12bp}{20bp}\selectfont}
\newcommand{\zufePrepareBody}{%
  \zufeBodyFont
  % ctex 的 skip 在字形框外。连同行框，本科章题到正文首行约 36–37bp，
  % 对应学校本科校样的一行段后距；硕博双倍行距的章题到首行约 53bp。
  \ifzufeBachelor
    \ctexset{chapter={beforeskip=38.5bp,afterskip=26bp},
      % 校样中段落与节题的基线距约 34/36bp，小节题约 32/35bp。
      section={beforeskip=21bp plus 1ex minus .2ex,afterskip=24.25bp plus .2ex},
      subsection={beforeskip=20.5bp plus 1ex minus .2ex,afterskip=24bp plus .2ex}}%
  \else
    \ctexset{chapter={format+={\baselineskip=35.2bp},beforeskip=27bp,afterskip=42.5bp},
      section={format={\xihei\centering\zihao{4}}},
      subsection={format={\xihei\raggedright\zihao{-4}},indent=2\ccwd}}%
  \fi}

% 本科目录标题下空一行，硕博目录标题下空两行。只在排目录时使用。
\newcommand{\zufePrepareContents}{%
  \setlength{\parskip}{0pt}%
  \ifzufeBachelor
    \ctexset{chapter={beforeskip=24bp,afterskip=18.5bp}}%
  \else
    \ctexset{chapter={beforeskip=28bp,afterskip=43.5bp}}%
  \fi}

\addtocontents{toc}{\protect\hypersetup{hidelinks}}

\renewcommand{\contentsname}{\normalfont\heiti\zihao{3}目\quad 录}
% 本科校样小四、1.5 倍行距打印为 23.3bp，硕博 Word 目录采用同一条目行距。
\newcommand{\zufeContentsEntry}{\setstretch{1}\songti\fontsize{12bp}{23.3bp}\selectfont}
\titlecontents{chapter}[0pt]{\zufeContentsEntry}
{\thecontentslabel\hspace{\ccwd}}{}
{\hspace{.5em}\titlerule*{.}\contentspage}
\newlength{\zufe@tocindent}
\setlength{\zufe@tocindent}{\ccwd}
\ifzufeBachelor\else\setlength{\zufe@tocindent}{2\ccwd}\fi
\titlecontents{section}[\zufe@tocindent]{\zufeContentsEntry}
{\thecontentslabel\hspace{\ccwd}}{}
{\hspace{.5em}\titlerule*{.}\contentspage}
\titlecontents{subsection}[2\zufe@tocindent]{\zufeContentsEntry}
{\thecontentslabel\hspace{\ccwd}}{}
{\hspace{.5em}\titlerule*{.}\contentspage}

\renewcommand{\frontmatter}{
  \pagenumbering{Roman}
  \pagestyle{ZUFEThesis}
}

\renewcommand{\mainmatter}{
  \pagenumbering{arabic}
  \pagestyle{ZUFEThesis}
}

\setlength{\abovecaptionskip}{11pt}
\setlength{\belowcaptionskip}{9pt}

% 本科图表题用五号楷体，研究生用五号宋体。长题也按整行居中。
\DeclareCaptionFont{zufecaption}{\linespread{1}\zihao{5}\ifzufeBachelor\mystkaiti\else\mystsong\fi}
\captionsetup[figure]{font=zufecaption,labelsep=quad,justification=centering}
\captionsetup[table]{font=zufecaption,labelsep=quad,justification=centering,skip=2pt}
% 表前默认留一行正文，独立于表内五号字的单倍行距。
\AddToHook{package/longtable/after}{\setlength{\LTpre}{20bp}}
\newcommand{\zufeFloatNumber}[1]{\arabic{chapter}\ifzufeBachelor.\else-\fi\arabic{#1}}
\renewcommand{\thefigure}{\zufeFloatNumber{figure}}
\renewcommand{\thetable}{\zufeFloatNumber{table}}

% Pandoc uses p{width} for wrapped columns. In graduate data tables these
% should align at the middle of each row, including explicitly sized columns.
\ExplSyntaxOn
\cs_new_protected:Npn \zufeCenteredTableColumns {
  \cs_set_eq:NN \zufe_original_longtable: \longtable
  \RenewDocumentCommand \longtable { O{c} m } {
    \tl_set:Nn \l_tmpa_tl {##2}
    \tl_replace_all:Nnn \l_tmpa_tl {p} {m}
    \exp_args:NnV \zufe_begin_longtable:nn {##1} \l_tmpa_tl
  }
}
\cs_new_protected:Npn \zufe_begin_longtable:nn #1#2 {\zufe_original_longtable:[#1]{#2}}
\ExplSyntaxOff

\newcommand{\zufeTableStyle}{%
  \linespread{1}\zihao{5}\songti\selectfont
  \ifzufeBachelor\else
    \zufeCenteredTableColumns
    \setlength{\heavyrulewidth}{1.5bp}%
    \setlength{\lightrulewidth}{0.75bp}%
  \fi}
% longtable 在第二页起重复表头；无题或只有一页的表不会出现续表题。
\newcommand{\zufeContinuationTitle}[1]{%
  \let\zufeEndFirstHead\endfirsthead
  \def\endfirsthead{\zufeEndFirstHead\caption*{续表\thetable\quad #1}\tabularnewline}}

\tolerance=1
\emergencystretch=\maxdimen
\hyphenpenalty=10000
\hbadness=10000

\renewcommand{\theequation}{\arabic{chapter}.\arabic{equation}}

\newcommand{\unnumchapter}[1]{
  \chapter*{\textmd{#1}}
  % \chapter* 已在标题上方创建导航目标，目录和书签沿用该目标。
  \addcontentsline{toc}{chapter}{#1}
  \setcounter{section}{0}
}

% 附录入口：让附录中的图、表、公式改用字母编号，与正文分开另行编号。
% \unnumchapter 用 \chapter*，不推进 chapter 也不复位计数器；若拿它当附录入口，
% 图、表、公式会继续沿用正文的编号（issue #8）。因此附录需要专用入口，
% 参考文献、致谢、结论等仍用 \unnumchapter。附录序号用独立计数器，与正文的
% chapter 计数无关：无论正文有几章，第一个附录都是 A。
% 编号规则（依据本科指导手册「正文中的编号」1.7 节）：
%   附录标题：附录A、附录B……
%   图、表：  A1、B2……（字母与数字之间不分隔）
%   公式：    A1、B2……（与图、表一致，与正文的 "章.序号" 不同）
\newcounter{zufe@appendix}
\newcommand{\zufeAppendix}[1]{%
  \stepcounter{zufe@appendix}%            附录序号 A、B、C……
  \renewcommand{\thechapter}{\Alph{zufe@appendix}}%
  \renewcommand{\thefigure}{\thechapter\arabic{figure}}%
  \renewcommand{\thetable}{\thechapter\arabic{table}}%
  \renewcommand{\theequation}{\thechapter\arabic{equation}}%
  % 结论、致谢用 \ctexset{section/number = \arabic{section}} 改写的是全局格式，
  % 若不在附录入口恢复，附录小节会显示为 1、2，与其子节的 A.1.1 不一致。
  \ctexset{section={number={\thechapter.\arabic{section}}}}%
  \setcounter{section}{0}%
  \setcounter{figure}{0}%
  \setcounter{table}{0}%
  \setcounter{equation}{0}%
  \ifzufeBachelor
    \chapter*{\textmd{附录\thechapter~~~~#1}}%
  \else
    % 硕博附录标题单独使用小四宋体的行框，附录结束后恢复正常章题。
    {\ctexset{chapter={beforeskip=14bp,afterskip=20bp}}%
     \chapter*{\normalfont\songti\zihao{-4}附录\thechapter\quad #1}}%
    \@afterheading
  \fi%
  \addcontentsline{toc}{chapter}{附录\thechapter~~~~#1}%
}

% 学位相关的页面编排入口（供 main.tex 调用，使 main.tex 与学位类型无关）---------
% Keep the English subtitle prefix in the Latin font selected for the surrounding text.
\newcommand{\zufeEnglishSubtitleDash}{{\makexeCJKinactive ——}}

% 封面：按学位类型选择 misc/<degree>/cover.tex
\newcommand{\zufeMakeCover}{\input{zufe-quarto-assets/misc/\zufeDegreeDir/cover}}

% 本科毕业论文保留声明，硕博盲审稿依学校装订规定省略声明与授权。
\newcommand{\zufeMakeStatement}{%
  \ifzufeBachelor
    \ifnum\reportStyle=0 \input{zufe-quarto-assets/misc/bachelor/statement}\fi
  \else
    \ifanony\else\input{zufe-quarto-assets/misc/\zufeDegreeDir/statement}\fi%
  \fi}

% 中英文扉页：仅硕士/博士
\newcommand{\zufeMakeTitlePages}{%
  \ifzufeBachelor\else
    \begingroup
      \input{zufe-quarto-assets/misc/\zufeDegreeDir/titlepage_cn}%
      \input{zufe-quarto-assets/misc/\zufeDegreeDir/titlepage_en}%
    \endgroup
  \fi}

% 硕博盲审稿需保留封底，但不能暴露学校地址、网址等来源信息。
\newcommand{\zufeMakeBackCover}{%
  \ifzufeBachelor\else
    \ifanony
      \clearpage\thispagestyle{empty}\null\clearpage
    \else
      \input{zufe-quarto-assets/misc/\zufeDegreeDir/backcover}%
    \fi
  \fi}

% 是否输出致谢：本科专业实践报告（reportStyle!=0）与匿名（盲审）版本不输出，其余均输出
% 致谢普遍包含导师、同门与课题组信息，盲审版按惯例隐去
\newif\ifzufeIncludeAcknowledgement
\AtBeginDocument{%
  \ifanony
    \zufeIncludeAcknowledgementfalse
  \else
    \ifzufeBachelor
      \ifnum\reportStyle=0
        \zufeIncludeAcknowledgementtrue
      \else
        \zufeIncludeAcknowledgementfalse
      \fi
    \else
      \zufeIncludeAcknowledgementtrue
    \fi
  \fi
}
% 学位相关的页面编排入口--------------------------------------------------------------



\RequirePackage{algorithm,algpseudocode,float}
\RequirePackage{lipsum}

% 伪代码跨页-----------------------------------------------------------------------
\makeatletter
\renewcommand{\ALG@name}{算法}
\newenvironment{breakablealgorithm}
  {% \begin{breakablealgorithm}
   \begin{center}
     \refstepcounter{algorithm}% New algorithm
     \hrule height.8pt depth0pt \kern2pt% \@fs@pre for \@fs@ruled
     \renewcommand{\caption}[2][\relax]{% Make a new \caption
       {\raggedright\textbf{\ALG@name~\thealgorithm} ##2\par}%
       \ifx\relax##1\relax % #1 is \relax
         \addcontentsline{loa}{algorithm}{\protect\numberline{\thealgorithm}##2}%
       \else % #1 is not \relax
         \addcontentsline{loa}{algorithm}{\protect\numberline{\thealgorithm}##1}%
       \fi
       \kern2pt\hrule\kern2pt
     }
  }{% \end{breakablealgorithm}
     \kern2pt\hrule\relax% \@fs@post for \@fs@ruled
   \end{center}
  }
\makeatother
% 伪代码跨页-----------------------------------------------------------------------

\RequirePackage{listings}
% 用来设置附录中代码的样式
\renewcommand\lstlistingname{代码}
\lstset{
    basicstyle          =   \sffamily,          % 基本代码风格
    keywordstyle        =   \bfseries,          % 关键字风格
    commentstyle        =   \rmfamily\itshape,  % 注释的风格，斜体
    stringstyle         =   \ttfamily,  % 字符串风格
    flexiblecolumns,                % 别问为什么，加上这个
    numbers             =   left,   % 行号的位置在左边
    showspaces          =   false,  % 是否显示空格，显示了有点乱，所以不现实了
    numberstyle         =   \zihao{-5}\ttfamily,    % 行号的样式，小五号，tt等宽字体
    showstringspaces    =   false,
    captionpos          =   t,      % 这段代码的名字所呈现的位置，t指的是top上面
    frame               =   lrtb,   % 显示边框
}

\lstdefinestyle{Python}{
    language        =   Python, % 语言选Python
    basicstyle      =   \zihao{-5}\ttfamily,
    numberstyle     =   \zihao{-5}\ttfamily,
    keywordstyle    =   \color{blue},
    keywordstyle    =   [2] \color{teal},
    stringstyle     =   \color{magenta},
    commentstyle    =   \color{red}\ttfamily,
    breaklines      =   true,   % 自动换行，建议不要写太长的行
    columns         =   fixed,  % 如果不加这一句，字间距就不固定，很丑，必须加
    basewidth       =   0.5em,
}

\lstdefinestyle{Java}{
    language        =   [AspectJ]Java, % 语言选Java
    basicstyle      =   \zihao{-5}\ttfamily,
    numberstyle     =   \zihao{-5}\ttfamily,
    keywordstyle    =   \color{blue},
    keywordstyle    =   [2] \color{teal},
    stringstyle     =   \color{magenta},
    commentstyle    =   \color{red}\ttfamily,
    breaklines      =   true,   % 自动换行，建议不要写太长的行
    columns         =   fixed,  % 如果不加这一句，字间距就不固定，很丑，必须加
    basewidth       =   0.5em,
}

\lstdefinestyle{C++}{
    language        =   c++, % 语言选Python
    basicstyle      =   \zihao{-5}\ttfamily,
    numberstyle     =   \zihao{-5}\ttfamily,
    keywordstyle    =   \color{blue},
    keywordstyle    =   [2] \color{teal},
    stringstyle     =   \color{magenta},
    commentstyle    =   \color{red}\ttfamily,
    breaklines      =   true,   % 自动换行，建议不要写太长的行
    columns         =   fixed,  % 如果不加这一句，字间距就不固定，很丑，必须加
    basewidth       =   0.5em,
}

\endinput
%%
%% End of file `zufe.cls'.
