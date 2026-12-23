from PySide6.QtCore import *
from PySide6.QtWidgets import *
from PySide6.QtGui import *
from PySide6.QtSvg import QSvgRenderer
import engine as e, feeds
import sys,csv,re
from concurrent.futures import ThreadPoolExecutor

paths={
'plus':'<path d="M5 12h14M12 5v14" stroke="#ffffff" stroke-width="2.5"/>',
'minus':'<path d="M6 6l12 12M6 18L18 6"/>',
'logo':'<rect width="24" height="24" rx="7" fill="#3264ee" stroke="none"/><path d="M5 15l5-6 4 5 5-6" stroke="white" stroke-width="2.5"/>',
'cloud':'<path fill="#f48120" stroke="none" d="M1 17q0-5 5-5C6 3 18 3 18 12Q23 12 23 18H1Z"/><path d="M3 15h12l2-2" stroke="white" stroke-width="1.4"/>',
'gauge':'<path d="M5 19a10 10 0 1 1 14 0M12 14l5-7" stroke="#3675ff" stroke-width="2.5"/><circle cx="12" cy="14" r="1.6" fill="#3675ff" stroke="none"/>',
'fast':'<path fill="#e50914" stroke="none" d="M6 2h4l4 11V2h4v20l-4-.6-4-11v11L6 22Z"/>',
'play':'<path d="M6 4l13 8-13 8Z" fill="white" stroke="none"/>',
'stop':'<rect x="5" y="5" width="14" height="14" rx="2" fill="white" stroke="none"/>',
'folder':'<path d="M2 6V4h7l3 3h10v13H2Z"/>',
'export':'<path d="M12 3v12m-5-5 5 5 5-5M3 16v5h18v-5"/>',
'network':'<rect x="9" y="2" width="6" height="6" rx="1"/><path d="M12 8v4H5v4m7-4h7v4"/><rect x="2" y="16" width="6" height="6" rx="1"/><rect x="16" y="16" width="6" height="6" rx="1"/>',
'peak':'<path d="M3 18l7-8 4 4 7-9m-7 0h7v7"/>',
'avg':'<path d="M2 12h5l3-8 5 16 3-8h4"/>',
'data':'<path d="M7 3v17l-5-5m15 6V4l5 5"/>',
'empty':'<circle cx="12" cy="12" r="3"/><path d="M6 6q-6 6 0 12M18 6q6 6 0 12M9 9q-3 3 0 6M15 9q3 3 0 6"/>'
}
def icon(key,color='#667793',size=44):
    pix=QPixmap(size,size)
    pix.fill(Qt.transparent)
    p=QPainter(pix)
    svg=f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8">{paths[key]}</svg>'
    QSvgRenderer(svg.encode()).render(p)
    p.end()
    return QIcon(pix)

def line(parent,vertical=False,pad=0,gap=10):
    box=(QVBoxLayout if vertical else QHBoxLayout)()
    if isinstance(parent,QLayout): parent.addLayout(box)
    else: parent.setLayout(box)
    box.setContentsMargins(pad,pad,pad,pad)
    box.setSpacing(gap)
    return box
def add(box,w,stretch=0):
    box.addWidget(w,stretch)
    return w
def label(box,t,kind='',stretch=0):
    w=add(box,QLabel(t),stretch)
    w.setObjectName(kind)
    w.setTextFormat(Qt.PlainText)
    return w
def button(box,t,fn,key='',kind='',stretch=0):
    w=add(box,QPushButton(t),stretch)
    w.setObjectName(kind)
    w.setCursor(Qt.PointingHandCursor)
    if key:w.setIcon(icon(key))
    w.clicked.connect(fn)
    return w
def panel(box,stretch=0):
    w=add(box,QFrame(),stretch)
    w.setObjectName('card')
    return w

PING_WORKERS=4

class Task(QThread):
    def __init__(self,args,groups):
        super().__init__()
        self.args,self.groups=args,groups
    def run(self):
        data,src,sec,mb,mode=self.args
        tasks=[]
        for tag,raw in data.items():
            for group in self.groups:
                chosen=None if group is None else {name for key,name in group if key==tag}
                if chosen is None or chosen:tasks.append((tag,raw,chosen))
        def execute(task):
            tag,raw,chosen=task
            if e.stop.is_set():return '已停止'
            status=e.run(raw,src,sec,mb,mode,chosen,tag)
            if chosen is None:e.events.put(('parsed',(tag,status)))
            return status
        with ThreadPoolExecutor(3 if mode=='parse' else len(self.groups)) as pool:
            out=list(pool.map(execute,tasks))
        if mode=='parse':
            ok=out.count('解析完成')
            self.msg=f'订阅解析完成  ·  成功 {ok} / {len(out)}'
        else:self.msg=next((m for m in out if m!='测速完成'),out[0])
        if e.stop.is_set():self.msg='已停止'

class Popup(QMenu):
    def __init__(self,parent):
        super().__init__(parent)
        self.setWindowFlag(Qt.NoDropShadowWindowHint,True)
        self.setWindowFlag(Qt.FramelessWindowHint,True)
        self.setStyleSheet("""
        QMenu {padding:6px; border:none; background:white; font:13px "Microsoft YaHei UI"}
        QMenu::item {padding:8px 34px 8px 12px}
        """)
        self.chosen=None
    def clipCorners(self):
        path=QPainterPath()
        path.addRoundedRect(QRectF(self.rect()),8,8)
        self.setMask(QRegion(path.toFillPolygon().toPolygon()))
    def resizeEvent(self,event):
        super().resizeEvent(event)
        self.clipCorners()
    def showEvent(self,event):
        super().showEvent(event)
        self.clipCorners()
    def paintEvent(self,event):
        painter=QPainter(self)
        painter.fillRect(self.rect(),Qt.white)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(QPen(QColor('#d5dfef'),1))
        painter.setBrush(QColor('white'))
        painter.drawRoundedRect(QRectF(self.rect()).adjusted(.5,.5,-.5,-.5),11,11)
        for act in self.actions():
            box=self.actionGeometry(act).adjusted(0,1,0,-1)
            selected=act==self.chosen
            hover=act==self.activeAction()
            if selected or hover:
                painter.setPen(Qt.NoPen)
                painter.setBrush(QColor('#e9f1ff' if selected else '#f1f5fb'))
                painter.drawRoundedRect(box,6,6)
            painter.setPen(QColor('#285edc' if selected else '#17253e'))
            painter.drawText(box.adjusted(11,0,-24,0),Qt.AlignLeft|Qt.AlignVCenter,act.text())
            if selected:
                x,y=box.right()-17,box.center().y()
                painter.setPen(QPen(QColor('#3264ed'),1.8,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
                painter.drawPolyline(QPolygon([QPoint(x-5,y),QPoint(x-2,y+3),QPoint(x+5,y-4)]))
        painter.end()

class Choice(QComboBox):
    def __init__(self):
        super().__init__()
        self.setCursor(Qt.PointingHandCursor)
        self.popup=Popup(self)
        self.popup.aboutToHide.connect(self.closed)
    def closed(self):
        self.setProperty('expanded',False)
        self.style().polish(self)
        self.update()
    def showPopup(self):
        if not self.count() or self.popup.isVisible():return
        menu=self.popup
        menu.clear()
        for i in range(self.count()):
            action=menu.addAction(self.itemText(i))
            if i==self.currentIndex():menu.chosen=action
            action.triggered.connect(lambda checked=False,i=i:self.choose(i))
        self.setProperty('expanded',True)
        self.style().polish(self)
        self.update()
        menu.setMinimumWidth(max(self.width(),132))
        size=menu.sizeHint()
        pos=self.mapToGlobal(QPoint(0,self.height()+5))
        screen=self.screen().availableGeometry()
        if pos.y()+size.height()>screen.bottom():
            pos.setY(self.mapToGlobal(QPoint(0,0)).y()-size.height()-5)
        pos.setX(max(screen.left(),min(pos.x(),screen.right()-size.width()+1)))
        menu.popup(pos)
        menu.setActiveAction(menu.chosen)
    def choose(self,i):
        self.setCurrentIndex(i)
        self.activated.emit(i)
    def hidePopup(self):
        self.popup.close()
        super().hidePopup()
    def wheelEvent(self,event):
        event.ignore()

class Number(QTableWidgetItem):
    def __lt__(self,b):
        return (self.data(Qt.UserRole) or -1)<(b.data(Qt.UserRole) or -1)

class Bars(QStyledItemDelegate):
    def paint(self,p,opt,idx):
        super().paint(p,opt,idx)
        v=idx.data(Qt.UserRole)
        if v is None:return
        r=opt.rect.adjusted(9,0,-84,0)
        if r.width()<10:return
        p.save()
        p.setPen(Qt.NoPen)
        p.setRenderHint(QPainter.Antialiasing)
        track=QRectF(r.left(),r.center().y()-3,r.width(),6)
        p.setBrush(QColor(128,145,180,40))
        p.drawRoundedRect(track,3,3)
        track.setWidth(max(4,r.width()*min(1,v/max(1,self.parent().peak))))
        p.setBrush(QColor('#18b589' if v>=100 else '#5186fc' if v>=20 else '#ed9c39'))
        p.drawRoundedRect(track,3,3)
        p.restore()

class Window(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowIcon(icon('logo',size=128))
        self.setWindowTitle('NodeBench  ·  Mihomo 节点测速')
        self.resize(1210,820)
        self.setMinimumSize(1010,680)
        self.conf=QSettings('NodeBench','Desktop')
        self.job=None
        self.raw=None
        self.items={}
        self.results={}
        self.geo={}
        self.mode='speed'
        self.peak=1
        self.closing=False
        self.controls=[]
        root=line(self,True,0,13)
        root.setContentsMargins(18,12,18,16)
        def combo(box,key,opts,default=0):
            c=add(box,Choice())
            c.addItems(opts)
            c.setCurrentIndex(int(self.conf.value(key,default)))
            c.currentIndexChanged.connect(lambda i:self.conf.setValue(key,i))
            return c
        self.entries=[]
        self.unparsed=False
        self.feedsBox=panel(root)
        fv=line(self.feedsBox,True,12,7)
        h=line(fv)
        label(h,'订阅地址','title')
        self.feedcount=label(h,'','muted')
        self.plus=button(h,'',lambda:self.addFeed(),'plus','plus')
        self.plus.setFixedSize(30,30)
        self.plus.setIconSize(QSize(20,20))
        self.plus.setToolTip('新增一行订阅')
        self.plus.setAccessibleName('新增一行订阅')
        h.addStretch()
        self.remember=add(h,QCheckBox('记住订阅'))
        self.remember.setToolTip('勾选后在解析时使用 Windows 当前用户加密保存。取消勾选立即清除保存的列表。')
        self.remember.setChecked(self.conf.contains('feeds2'))
        self.remember.toggled.connect(self.rememberChanged)
        button(h,'解析已选',self.parse,kind='soft')
        self.area=add(fv,QScrollArea())
        self.area.setWidgetResizable(True)
        self.area.setFrameShape(QFrame.NoFrame)
        self.area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.sheet=QWidget()
        self.sheet.setObjectName('sheet')
        self.fields=line(self.sheet,True,0,6)
        self.fields.setAlignment(Qt.AlignTop)
        self.area.setWidget(self.sheet)
        self.controls.append(self.feedsBox)
        form=line(panel(root),True,12,8)
        h=line(form)
        label(h,'测速来源','bold')
        self.group=QButtonGroup(self)
        for i,(key,t) in enumerate(zip(['cloud','gauge','fast'],['Cloudflare','Speedtest','Netflix  ·  FAST.com'])):
            b=button(h,'  '+t,lambda:None,key,'source',1)
            b.setIconSize(QSize(26,26))
            b.setCheckable(True)
            self.group.addButton(b,i)
            self.controls.append(b)
        self.group.button(int(self.conf.value('src',0))).setChecked(True)
        self.group.idClicked.connect(lambda i:self.conf.setValue('src',i))
        h=line(form)
        def spin(t,key,maxi,default,suffix):
            label(h,t,'muted')
            w=add(h,QSpinBox())
            w.setRange(1,maxi)
            w.setValue(int(self.conf.value(key,default)))
            w.setSuffix(suffix)
            w.valueChanged.connect(lambda v:self.conf.setValue(key,v))
            self.controls.append(w)
            return w
        self.sec=spin('测速时长','sec',120,8,' 秒')
        self.mb=spin('单节点上限','mb',2048,32,' MiB')
        self.workers=spin('测速并发','threads',4,1,' 路')
        self.workers.setToolTip('多路测速会共享本机带宽')
        h.addStretch()
        self.auto=add(h,QCheckBox('测速时查 IP'))
        self.auto.setChecked(bool(int(self.conf.value('ping0',0))))
        self.auto.toggled.connect(lambda b:self.conf.setValue('ping0',int(b)))
        self.auto.setToolTip('通过所选节点请求 ping0.cc/geo，查询时间不计入下载速度')
        ping=button(h,'Ping0 检测',lambda:self.start(ip=True),kind='soft')
        ping.setToolTip(f'自动并发查询，最多 {PING_WORKERS} 路，不受测速并发设置影响')
        self.controls.extend([self.auto,ping])
        self.go=button(h,'  开始测速',self.start,'play','primary')
        h=line(root)
        self.stats=[]
        for key,title,color in zip(['network','peak','avg','data'],['节点总数','最高下载速度','平均下载速度','已读流量'],['#4c79f4','#16b38f','#9567ee','#ed9937']):
            row=line(panel(h,1),False,13)
            badge=label(row,'')
            badge.setFixedSize(40,40)
            badge.setAlignment(Qt.AlignCenter)
            badge.setStyleSheet(f'background: #18{color[1:]};border-radius:12px')
            badge.setPixmap(icon(key,color).pixmap(23,23))
            v=line(row,True,0,0)
            label(v,title,'muted')
            data=line(v)
            self.stats.append((label(data,'—','metric'),label(data,'','muted')))
            data.addStretch()
            row.addStretch(0)
        v=line(panel(root,1),True,12,8)
        h=line(v)
        label(h,'节点列表','title')
        self.count=label(h,'','muted')
        h.addStretch()
        self.view=add(h,Choice())
        self.view.addItems(['测速结果','出口 IP'])
        self.view.setToolTip('切换测速与 Ping0 检测结果')
        self.find=add(h,QLineEdit())
        self.find.setPlaceholderText('搜索订阅、节点或 IP')
        self.find.setClearButtonEnabled(True)
        self.find.setFixedWidth(182)
        self.find.textChanged.connect(self.filter)
        self.state=add(h,Choice())
        self.state.addItems(['全部状态','等待中','测速中','已完成','失败','已停止'])
        self.state.currentIndexChanged.connect(self.filter)
        self.unit=combo(h,'unit',['Mbps','MB/s'])
        self.unit.currentIndexChanged.connect(self.refresh)
        button(h,'  导出 CSV',self.export,'export')
        self.table=QTableWidget(0,13)
        t=self.table
        t.setHorizontalHeaderLabels(['节点名称','协议','首字节 ms','下载速度','流量 MiB','测速源','状态','出口 IP','归属地','ASN','运营商','IP 状态','所属订阅'])
        t.verticalHeader().hide()
        t.verticalHeader().setDefaultSectionSize(42)
        t.setSelectionBehavior(QAbstractItemView.SelectRows)
        t.setEditTriggers(QAbstractItemView.NoEditTriggers)
        t.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        t.setHorizontalScrollMode(QAbstractItemView.ScrollPerPixel)
        t.setWordWrap(False)
        t.setShowGrid(False)
        t.horizontalHeader().setDefaultAlignment(Qt.AlignLeft|Qt.AlignVCenter)
        for i,w in enumerate([240,126,102,200,100,140,104,180,180,104,195,96,128]):
            t.setColumnWidth(i,w)
        t.horizontalHeader().setSectionResizeMode(0,QHeaderView.Stretch)
        t.horizontalHeader().moveSection(12,1)
        self.view.currentIndexChanged.connect(self.switch)
        self.switch(0)
        t.setItemDelegateForColumn(3,Bars(self))
        t.setContextMenuPolicy(Qt.CustomContextMenu)
        t.customContextMenuRequested.connect(self.menu)
        t.itemChanged.connect(lambda x:self.selected() if x.column()==0 else None)
        t.setSortingEnabled(True)
        t.sortItems(3,Qt.DescendingOrder)
        slot=QStackedLayout()
        v.addLayout(slot,1)
        slot.addWidget(t)
        empty=QWidget()
        col=line(empty,True,0,5)
        col.addStretch()
        for text,kind in [('', ''),('还没有节点','title'),('点击 ＋ 添加多条订阅，或一次粘贴多行链接','muted')]:
            l=label(col,text,kind)
            l.setAlignment(Qt.AlignCenter)
            if not text:l.setPixmap(icon('empty','#6189f7').pixmap(42,42))
        col.addStretch()
        slot.addWidget(empty)
        self.stack=slot
        h=line(v)
        for i,text in enumerate(['全选','反选','清空选择']):
            button(h,text,lambda _,i=i:self.select(i),kind='link')
        h.addStretch()
        self.note=label(h,'','muted')
        h=line(root)
        self.msg=label(h,'就绪','muted')
        self.msg.setMaximumWidth(580)
        self.bar=add(h,QProgressBar(),1)
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(6)
        self.counter=label(h,'0 / 0','muted')
        self.credit=label(h,'by HWX.','credit')
        self.styleUI()
        self.reset()
        try:stored=feeds.load(self.conf)
        except Exception:
            stored=[]
            self.msg.setText('无法读取已保存的订阅')
        for row in stored or [['','',True]]:self.addFeed(*row)
        self.entries[0][3].setFocus()
        self.area.verticalScrollBar().setValue(0)
        self.setAcceptDrops(True)
        self.timer=QTimer(self)
        self.timer.timeout.connect(self.poll)
        self.timer.start(100)

    def switch(self,index):
        for col in range(1,12):
            self.table.setColumnHidden(col,(col<7)==bool(index))
        self.table.horizontalHeader().setMinimumSectionSize(80)
        self.table.horizontalHeader().setSectionResizeMode(0,QHeaderView.Stretch)
        self.state.setEnabled(not index)
        if hasattr(self,'note'): self.filter()
    def showEvent(self,event):
        super().showEvent(event)
        if sys.platform=='win32':
            import ctypes as ct
            try:
                apply=ct.windll.dwmapi.DwmSetWindowAttribute
                hwnd=ct.c_void_p(int(self.winId()))
                for key,value in [(20,0),(35,0xfbf6f3),(36,0x3e2517)]:
                    color=ct.c_uint32(value)
                    apply(hwnd,key,ct.byref(color),ct.sizeof(color))
            except (AttributeError,OSError):
                pass

    def styleUI(self):
        bg,card,ink,muted,border,soft,blue=('#f3f6fb','#ffffff','#17253e','#64748b','#dde4ef','#ecf3ff','#265fe0')
        thumb,hover=('#c0ccde','#8fa5c4')
        base=e.HOME.as_posix()
        self.setStyleSheet(f"""
        QWidget {{color:{ink}; font: 13px "Microsoft YaHei UI";}}
        Window {{background:{bg}}}
        QLabel {{background:transparent}}
        #metric {{font: bold 24px "Segoe UI"}}
        #bold,#source {{font-weight:600}}
        #muted {{color:{muted}}}
        #credit {{color:#607493;font:600 13px "Segoe UI";padding-left:12px;border-left:1px solid #d5dfed}}
        #title {{font-size:16px;font-weight:600}}
        #card {{background:{card};border:1px solid {border};border-radius:14px}}
        QLineEdit,QComboBox,QSpinBox,QPushButton {{background:{card};border:1px solid {border};border-radius:7px;padding:0 11px;min-height:33px}}
        QComboBox,QSpinBox {{padding-right:18px}}
        QComboBox::drop-down {{border:none;width:23px}}
        QSpinBox::up-button,QSpinBox::down-button {{border:none;width:24px;height:16px}}
        QSpinBox::up-arrow {{image:url("{base}/up.svg");width:11px;height:11px}}
        QComboBox::down-arrow,QSpinBox::down-arrow {{image:url("{base}/down.svg");width:11px;height:11px}}
        QComboBox:hover,QComboBox:focus,QComboBox[expanded="true"] {{border-color:#7197f7;background:#f8fbff}}
        QComboBox[expanded="true"]::down-arrow {{image:url("{base}/up.svg")}}
        QComboBox:disabled,QSpinBox:disabled,QPushButton:disabled {{color:#91a0b7;background:#f6f8fc}}
        QCheckBox {{spacing:7px}}
        QCheckBox::indicator,QTableWidget::indicator {{width:14px;height:14px;background:white;border:1px solid #b6c4d9;border-radius:4px}}
        QCheckBox::indicator:hover,QTableWidget::indicator:hover {{border-color:#487cf5}}
        QCheckBox::indicator:checked,QTableWidget::indicator:checked {{background:#3264ed;border-color:#3264ed;image:url("{base}/tick.svg")}}
        QCheckBox::indicator:disabled {{border-color:#c9d2e2}}
        QTableWidget::item:hover {{background:#f6f9ff}}
        QTableWidget::item:selected {{background:#ecf3ff}}
        QHeaderView::section:hover {{background:#eaf0fc;color:#3264ed}}
        QPushButton:focus {{border-color:#7197f7}}
        QPushButton:pressed {{background:#e6efff}}
        #primary:pressed {{background:#1f46ba}}
        QLineEdit {{selection-background-color:#dbe8ff;selection-color:#183b81}}
        QPushButton:hover,QLineEdit:focus,QSpinBox:focus {{border-color:{blue};background:{soft}}}
        #source {{min-height:44px;font-size:15px}}
        #source:checked {{border:2px solid #4b7af3;background:{soft};color:{blue}}}
        #soft,#link {{color:{blue};background:{soft};border:none;font-weight:600}}
        #link {{background:transparent;min-height:24px;padding:0 4px}}
        #link:hover,#soft:hover {{color:#679eff}}
        #primary {{background:#3264ed;color:white;font-weight:600;min-width:134px;min-height:37px;border:none}}
        #primary:hover {{background:#2453d0}}
        #primary:disabled {{background:#8196be}}
        QTableWidget {{background:{card};border:none;selection-background-color:{soft};selection-color:{ink};outline:none}}
        QTableWidget::item {{padding:4px 7px;border-bottom:1px solid {border}}}
        QHeaderView::section {{background:{bg};padding:8px 6px;border:none;color:{muted}}}
        QAbstractScrollArea::corner {{background:{card};border:none}}
        QScrollBar {{background:{card};border:none;margin:0;padding:0}}
        QScrollBar:vertical {{width:12px}}
        QScrollBar:horizontal {{height:12px}}
        QScrollBar::handle:vertical {{background:{thumb};min-height:36px;margin:2px 3px;border-radius:3px}}
        QScrollBar::handle:horizontal {{background:{thumb};min-width:36px;margin:3px 2px;border-radius:3px}}
        QScrollBar::handle:hover {{background:{hover}}}
        QScrollBar::handle:pressed {{background:{blue}}}
        QScrollBar::add-line,QScrollBar::sub-line {{height:0;width:0;border:none;background:transparent}}
        QScrollBar::add-page,QScrollBar::sub-page {{background:transparent;border:none}}
        QProgressBar {{background:{border};border-radius:3px}}
        QProgressBar::chunk {{background:#4179f6;border-radius:3px}}
        #sheet,QScrollArea {{background:white;border:none}}
        #plus {{background:#3264ed;border:0;border-radius:8px;min-height:28px;padding:0}}
        #plus:hover {{background:#204fcc}}
        #small {{background:#f3f6fc;border:none;min-height:32px;padding:0 8px}}
        #small:hover {{background:#dfeaff}}
        #remove {{background:white;border:none;min-height:32px;padding:0}}
        #remove:hover {{background:#ffebeb}}
        QToolTip {{background:{card};color:{ink};border:1px solid {border};padding:5px 7px}}
        """)
    def dragEnterEvent(self,event):
        if not self.job and event.mimeData().hasUrls():event.acceptProposedAction()
    def rememberChanged(self,checked):
        if not checked:
            try:feeds.save(self.conf,[],False)
            except OSError:self.msg.setText('无法清除本机保存的订阅')
        else:self.msg.setText('点击解析已选后保存订阅列表')
    def dropEvent(self,event):
        if not self.job:
            self.insertFeeds(None,[u.toLocalFile() if u.isLocalFile() else u.toString() for u in event.mimeData().urls()])
    def insertFeeds(self,target,lines):
        for uri in lines:
            if not uri:continue
            if target is None:target=next((x[3] for x in self.entries if not x[3].text().strip()),None)
            if target is None:self.addFeed('',uri)
            else:target.setText(uri)
            target=None
    def browse(self,target):
        paths=QFileDialog.getOpenFileNames(self,'选择一个或多个订阅文件')[0]
        self.insertFeeds(target,paths)
    def fitRows(self):
        self.area.setFixedHeight(min(len(self.entries),3 if self.height()>=795 else 2 if self.height()>=720 else 1)*43-6)
        self.sheet.setMinimumHeight(len(self.entries)*43-6)
        self.feedcount.setText(f'已选 {sum(x[1].isChecked() for x in self.entries)} / {len(self.entries)}')
    def resizeEvent(self,event):
        super().resizeEvent(event)
        if getattr(self,'entries',None):self.fitRows()
    def addFeed(self,tag='',uri='',on=True):
        frame=add(self.fields,QWidget())
        frame.setFixedHeight(37)
        row=line(frame,False,0,8)
        check=add(row,QCheckBox())
        check.setChecked(on)
        check.setToolTip('参与本次解析')
        title=add(row,QLineEdit())
        title.setFixedWidth(126)
        title.setMaxLength(36)
        i=1
        while any(x[2].text()==f'订阅 {i}' for x in self.entries):i+=1
        title.setText(tag or f'订阅 {i}')
        title.setPlaceholderText('订阅名称')
        title.setToolTip('可编辑名称，将显示在节点列表中')
        address=add(row,feeds.Address(),1)
        address.setPlaceholderText('粘贴订阅链接或文件路径，支持多行粘贴')
        address.setText(uri)
        address.setClearButtonEnabled(True)
        address.returnPressed.connect(self.parse)
        address.multiple.connect(lambda data:self.insertFeeds(address,data))
        button(row,'  文件',lambda:self.browse(address),'folder','small')
        state=label(row,'待解析' if on else '未启用','muted')
        state.setFixedWidth(80)
        state.setAlignment(Qt.AlignCenter)
        remove=button(row,'',lambda:self.removeFeed(entry),'minus','remove')
        remove.setFixedWidth(31)
        remove.setToolTip('删除这一行')
        entry=(frame,check,title,address,state)
        self.entries.append(entry)
        def changed():
            state.setText('待解析' if check.isChecked() else '未启用')
            state.setToolTip('')
            state.setStyleSheet('')
            self.fitRows()
            if self.raw:
                self.unparsed=True
                self.msg.setText('订阅已修改，请重新解析。下方保留上次结果。')
        title.textChanged.connect(changed)
        address.textChanged.connect(changed)
        check.toggled.connect(changed)
        self.fitRows()
        address.setFocus()
        QTimer.singleShot(0,lambda:self.area.verticalScrollBar().setValue(self.area.verticalScrollBar().maximum()) if entry in self.entries and address==self.focusWidget() else None)
    def removeFeed(self,entry):
        self.entries.remove(entry)
        entry[0].hide()
        entry[0].deleteLater()
        if not self.entries:self.addFeed()
        self.fitRows()
        if self.raw:
            self.unparsed=True
            self.msg.setText('订阅已修改，请重新解析。下方保留上次结果。')
        if self.remember.isChecked():
            try:feeds.save(self.conf,self.feedRows(),True)
            except OSError:self.msg.setText('未能更新本机保存的订阅')
    def feedRows(self):
        return [[t.text().strip(),u.text().strip(),c.isChecked()] for _,c,t,u,_ in self.entries if u.text().strip()]
    def reset(self):
        self.raw=None
        self.items.clear()
        self.results.clear()
        self.geo.clear()
        self.table.setRowCount(0)
        self.stack.setCurrentIndex(1)
        self.bar.setValue(0)
        self.counter.setText('0 / 0')
        self.msg.setText('就绪')
        self.refresh()
        self.selected()
    def selected(self):
        n=sum(x[0].checkState()==Qt.Checked for x in self.items.values())
        self.count.setText(f'已选 {n} / {len(self.items)}')
    def select(self,mode):
        if self.job:return
        with QSignalBlocker(self.table):
            for x in self.items.values():
                if not self.table.isRowHidden(x[0].row()):
                    x[0].setCheckState(Qt.Checked if mode==0 or (mode==1 and x[0].checkState()!=Qt.Checked) else Qt.Unchecked)
        self.selected()
    def filter(self,*_):
        q=self.find.text().casefold()
        visible=0
        for n,x in self.items.items():
            ok=q in ' '.join((*n,x[1].text(),*self.geo.get(n,()))).casefold() and (self.view.currentIndex() or not self.state.currentIndex() or x[6].text()==self.state.currentText())
            self.table.setRowHidden(x[0].row(),not ok)
            visible+=ok
        self.note.setText(f'显示 {visible} 个节点  ·  仅测速可见且已勾选的节点' if self.items else '')
    def menu(self,pos):
        x=self.table.itemAt(pos)
        if not x or self.job:return
        name=(self.table.item(x.row(),12).text(),self.table.item(x.row(),0).text())
        menu=Popup(self)
        menu.addAction('单独测速',lambda:self.start(False,[name]))
        menu.addAction('单独检测 IP',lambda:self.start(False,[name],True))
        if self.geo.get(name,[''])[0]:
            menu.addAction('复制出口 IP',lambda:QApplication.clipboard().setText(self.geo[name][0]))
        menu.addAction('复制节点名称',lambda:QApplication.clipboard().setText(name[1]))
        menu.exec(self.table.viewport().mapToGlobal(pos))
        menu.deleteLater()
    def parse(self):
        if self.job:return
        rows=self.feedRows()
        enabled={n:u for n,u,on in rows if on}
        if not enabled:
            self.msg.setText('请勾选并填写至少一条订阅')
            return
        if len({n.casefold() for n,_,_ in rows})!=len(rows) or any(not n or '://' in n for n,_,_ in rows):
            self.msg.setText('请给每条订阅填写不同的名称')
            return
        if len(set(enabled.values()))!=len(enabled):
            self.msg.setText('选中的订阅地址重复，请取消勾选重复行')
            return
        try:feeds.save(self.conf,rows,self.remember.isChecked())
        except OSError:
            self.msg.setText('保存失败，请取消记住订阅后重试')
            return
        self.reset()
        self.raw={}
        self.unparsed=False
        self.feedlabels={}
        for _,c,t,u,state in self.entries:
            if c.isChecked() and u.text().strip():
                self.feedlabels[t.text().strip()]=state
                state.setText('解析中')
                state.setStyleSheet('color:#3264ed')
        self.find.clear()
        self.state.setCurrentIndex(0)
        self.view.setCurrentIndex(0)
        self.launch(enabled,[None],0,'parse')
    def launch(self,sub,groups,n,mode="speed"):
        self.mode=mode
        self.parallel=len(groups)
        e.stop.clear()
        self.total=n
        self.done=0
        self.active=set()
        self.bar.setRange(0,n)
        self.bar.setValue(0)
        self.counter.setText(f'0 / {n}')
        self.msg.setText('正在解析订阅…' if not n else (f'Ping0 · 自动 {self.parallel} 路并发…' if mode=='ip' else '正在启动测速…'))
        for c in self.controls:c.setEnabled(False)
        self.go.setText('  停止')
        self.go.setIcon(icon('stop'))
        self.job=Task((sub,e.sources[self.group.checkedId()],self.sec.value(),self.mb.value(),mode),groups)
        self.job.start()
    def start(self,checked=False,names=None,ip=False):
        if self.job:
            e.stop.set()
            self.go.setEnabled(False)
            self.msg.setText('正在停止，等待网络请求结束…')
            return
        if self.unparsed:
            self.msg.setText('订阅已修改，请重新解析后再测速')
            return
        if not self.raw:
            self.msg.setText('请先解析订阅，确认要测速的节点')
            return
        if names is None:
            names=[n for n,x in self.items.items() if x[0].checkState()==Qt.Checked and not self.table.isRowHidden(x[0].row())]
        if not names:
            self.msg.setText('请勾选需要测试的可见节点')
            return
        mode='ip' if ip else ('both' if self.auto.isChecked() else 'speed')
        self.view.setCurrentIndex(int(ip))
        self.table.setSortingEnabled(False)
        for n in names:
            if mode!='speed':
                self.geo.pop(n,None)
                for item in self.items[n][7:12]:
                    item.setText('—')
                    item.setToolTip('')
                self.items[n][11].setText('等待中')
            if ip:continue
            self.results.pop(n,None)
            self.updateRow(n,'等待中')
        k=min(PING_WORKERS if ip else self.workers.value(),len(names))
        self.launch(self.raw,[set(names[i::k]) for i in range(k)],len(names),mode)
        self.refresh()
    def updateRow(self,n,status,rate=None,mb=None,first=None,detail=''):
        x=self.items[n]
        for i,num in [(2,first),(3,rate),(4,mb)]:
            x[i].setData(Qt.UserRole,num)
            if num is None:x[i].setText('—')
            elif i==2:x[i].setText(str(num))
            else:x[i].setText(f'{num/(8 if i==3 and self.unit.currentIndex() else 1):.2f}')
        x[5].setText(self.results[n][1] if n in self.results else (e.sources[self.group.checkedId()] if status=='测速中' else '—'))
        x[6].setText(status)
        x[6].setForeground(QColor({'已完成':'#12ac81','测速中':'#5184fc','失败':'#ef625e'}.get(status,'#8694ab')))
        x[6].setToolTip(detail)
    def refresh(self,*args):
        if args:
            for x in self.items.values():
                v=x[3].data(Qt.UserRole)
                if v is not None:x[3].setText(f'{v/(8 if self.unit.currentIndex() else 1):.2f}')
        speeds=[r[2] for r in self.results.values() if r[2]!='']
        self.peak=max(speeds,default=1)
        unit=self.unit.currentText()
        self.table.horizontalHeaderItem(3).setText('下载速度  '+unit)
        traffic=sum(x[4].data(Qt.UserRole) or 0 for x in self.items.values())
        def fmt(v):return f'{v/(8 if self.unit.currentIndex() else 1):.2f}' if speeds else '—'
        for (num,u),(v,t) in zip(self.stats,[(str(len(self.items)),'个'),(fmt(self.peak),unit),(fmt(sum(speeds)/max(1,len(speeds))),unit),(f'{traffic:.1f}','MiB')]):
            num.setText(v)
            num.setMinimumWidth(num.sizeHint().width())
            u.setText(t)
        self.layout().activate()
        self.table.viewport().update()
        self.filter()
    def populate(self,data):
        tag,raw,nodes=data
        self.raw[tag]=raw
        offset=self.table.rowCount()
        self.table.setSortingEnabled(False)
        self.table.setRowCount(offset+len(nodes))
        with QSignalBlocker(self.table):
            for i,(n,kind) in enumerate(nodes,offset):
                x=[QTableWidgetItem(n),QTableWidgetItem(kind),Number(),Number(),Number(),QTableWidgetItem(),QTableWidgetItem()]+[QTableWidgetItem("—") for _ in range(5)]
                x[0].setCheckState(Qt.Checked)
                x[0].setToolTip(n)
                x.append(QTableWidgetItem(tag))
                x[12].setForeground(QColor('#3465d3'))
                x[12].setToolTip(tag)
                n=(tag,n)
                self.items[n]=x
                for j,item in enumerate(x):
                    if j in (2,3,4):item.setTextAlignment(Qt.AlignRight|Qt.AlignVCenter)
                    self.table.setItem(i,j,item)
                self.updateRow(n,'等待中')
        self.stack.setCurrentIndex(0)
        self.selected()
    def poll(self):
        if not self.job:return
        finished=self.job.isFinished()
        dirty=False
        while not e.events.empty():
            event,d=e.events.get()
            dirty=True
            if event=='nodes':self.populate(d)
            elif event=='parsed':
                tag,status=d
                state=self.feedlabels[tag]
                ok=tag in self.raw
                state.setText(f'{sum(k[0]==tag for k in self.items)} 个节点' if ok else '解析失败')
                state.setStyleSheet('color:#099976' if ok else 'color:#dd475a')
                state.setToolTip(status)
            elif event=='progress':
                n=d[2]
                self.active.add(n)
                if self.mode!='speed':self.items[n][11].setText('查询中')
                if self.mode!='ip':self.updateRow(n,'测速中')
                self.msg.setText((f'Ping0 · 自动 {self.parallel} 路并发  ·  ' if self.mode=='ip' else '正在测速  ·  ')+' / '.join(n)[:44])
            elif event=='geo':
                n,geo=d
                self.geo[n]=geo
                for item,value in zip(self.items[n][7:12],(*geo[:4],'失败' if geo[4] else ('IPv6' if ':' in geo[0] else 'IPv4'))):
                    item.setText(value or '—')
                    item.setToolTip(geo[4] or value)
                self.items[n][11].setForeground(QColor('#ef625e' if geo[4] else '#12ac81'))
                if self.mode=='ip':
                    self.active.discard(n)
                    self.done+=1
                    self.bar.setValue(self.done)
                    self.counter.setText(f'{self.done} / {self.total}')
            elif event=='live':self.updateRow(d[0],'测速中',d[1],d[2])
            elif event=='row':
                n,src,v,_,first,mb,detail=d
                self.results[n]=d
                self.active.discard(n)
                self.updateRow(n,'已完成' if v!='' else '失败',v if v!='' else None,mb or None,first if first!='' else None,detail)
                self.done+=1
                self.bar.setValue(self.done)
                self.counter.setText(f'{self.done} / {self.total}')
        if finished:
            if self.mode=='parse':
                for state in self.feedlabels.values():
                    if state.text()=='解析中':state.setText('已停止')
            for n in self.active:
                if self.mode!='ip':self.items[n][6].setText('已停止')
                if self.mode!='speed' and n not in self.geo:self.items[n][11].setText('已停止')
            if self.mode=='both' and self.geo:self.view.setCurrentIndex(1)
            message=self.job.msg
            if self.mode=='ip':
                message+=f'  ·  {self.parallel} 路并发  ·  成功 {sum(bool(self.geo.get(n,("",))[0]) for group in self.job.groups for n in group)} / {self.total}'
            self.msg.setText(message)
            self.job=None
            self.bar.setRange(0,max(1,self.total))
            self.bar.setValue(self.done)
            self.go.setIcon(icon('play'))
            self.go.setText('  开始测速')
            self.go.setEnabled(True)
            for c in self.controls:c.setEnabled(True)
            self.table.setSortingEnabled(True)
            self.table.sortItems(3,Qt.DescendingOrder)
            dirty=True
            if self.closing:self.close()
        if dirty:self.refresh()
    def closeEvent(self,event):
        if self.job:
            self.closing=True
            self.start()
            event.ignore()
        else:event.accept()
    def export(self):
        if not self.results and not self.geo:
            self.msg.setText('还没有可导出的结果')
            return
        file=QFileDialog.getSaveFileName(self,'导出测速结果','NodeBench.csv','CSV (*.csv)')[0]
        if not file:return
        try:
            with open(file,'w',encoding='utf-8-sig',newline='') as out:
                w=csv.writer(out)
                w.writerow(['所属订阅','节点','测速源','Mbps','MiB/s','首字节 ms','流量 MiB','服务器或错误','协议','出口 IP','归属地','ASN','运营商','IP 检测错误'])
                records=[self.results.get(n,(n,"","","","","","")) for n in self.items if n in self.results or n in self.geo]
                for r in sorted(records,key=lambda a:a[2] or -1,reverse=True):
                    w.writerow(["'"+x if isinstance(x,str) and x.lstrip().startswith(('=','+','-','@')) else x for x in (*r[0],*r[1:],self.items[r[0]][1].text(),*self.geo.get(r[0],("",)*5))])
            self.msg.setText('结果已导出')
        except OSError as exc:QMessageBox.warning(self,'保存失败',str(exc))

if __name__=='__main__':
    app=QApplication(sys.argv)
    app.styleHints().setColorScheme(Qt.ColorScheme.Light)
    app.setStyle('Fusion')
    win=Window()
    win.show()
    sys.exit(app.exec())







