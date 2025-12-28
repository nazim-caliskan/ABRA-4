import sys, math, requests
from PySide6.QtCore import Qt, QPointF, QRectF
from PySide6.QtGui import QPainter, QPen, QBrush, QFont
from PySide6.QtWidgets import (QApplication,QMainWindow,QWidget,QVBoxLayout,QGridLayout,QGroupBox,QLabel,
                               QLineEdit,QComboBox,QPushButton,QSlider,QTableWidget,QTableWidgetItem,QMessageBox)

API="http://127.0.0.1:5000"
fmt=lambda x:"" if x is None else str(x)

class Canvas(QWidget):
    def __init__(s):
        super().__init__(); s.setMinimumHeight(420)
        s.raw=[]; s.pts=[]; s.b=None
        s.yaw,s.pitch,s.zoom=35.0,25.0,1.0; s.pan=QPointF(0,0); s.zg=1.5
        s.mode=None; s.last=None

    def reset(s): s.yaw,s.pitch,s.zoom=35.0,25.0,1.0; s.pan=QPointF(0,0); s.update()
    def set_zg(s,v): s.zg=max(.1,min(6.0,v)); s._rebuild(); s.update()
    def set_points(s,raw): s.raw=raw; s._rebuild(); s.update()

    def _rebuild(s):
        s.pts=[(float(p["lon"]),float(p["lat"]),float(p["alt"])) for p in s.raw
               if p.get("lon") is not None and p.get("lat") is not None and p.get("alt") is not None]
        if not s.pts: s.b=None; return
        xs=[a for a,_,_ in s.pts]; ys=[b for _,b,_ in s.pts]; zs=[c for *_,c in s.pts]
        s.b=(min(xs),max(xs),min(ys),max(ys),min(zs),max(zs))

    def wheelEvent(s,e):
        d=e.angleDelta().y()
        if not d: return
        s.zoom=max(.25,min(10.0,s.zoom*(1.15 if d>0 else 1/1.15))); s.update()

    def mousePressEvent(s,e):
        s.last=QPointF(e.position())
        s.mode="rot" if e.button()==Qt.LeftButton else "pan" if e.button()==Qt.RightButton else None

    def mouseMoveEvent(s,e):
        if not s.last or not s.mode: return
        p=QPointF(e.position()); dx,dy=p.x()-s.last.x(), p.y()-s.last.y(); s.last=p
        if s.mode=="rot":
            s.yaw+=dx*.35; s.pitch=max(-85.0,min(85.0,s.pitch+dy*.35)); s.update()
        else:
            s.pan+=QPointF(dx,dy); s.update()

    def mouseReleaseEvent(s,e): s.mode=None; s.last=None

    # ---- 3D math ----
    def W(s,lon,lat,alt):
        mnx,mxx,mny,mxy,mnz,mxz=s.b; ex=max(mxx-mnx,1e-12); ey=max(mxy-mny,1e-12); ez=max(mxz-mnz,1e-12)
        x=(lon-mnx)/ex-.5; y=(lat-mny)/ey-.5; z=((alt-mnz)/ez-.5)*s.zg
        return x,y,z

    def R(s,x,y,z):
        ya,pi=math.radians(s.yaw), math.radians(s.pitch)
        x,y = x*math.cos(ya)-y*math.sin(ya), x*math.sin(ya)+y*math.cos(ya)
        y,z = y*math.cos(pi)-z*math.sin(pi), y*math.sin(pi)+z*math.cos(pi)
        return x,y,z

    def P(s,x,y,z):
        d=3.2; y+=d; y=max(y,1e-6); f=1.25
        return (x/y)*f, -(z/y)*f, y

    def paintEvent(s,e):
        qp=QPainter(s); qp.setRenderHint(QPainter.Antialiasing, True); qp.fillRect(s.rect(), Qt.white)
        if not s.b or len(s.pts)<2: qp.setPen(QPen(Qt.gray)); qp.drawText(QPointF(10,20),"Veri yok."); qp.end(); return

        zH=.5*s.zg
        C=[(-.5,-.5,-zH),(.5,-.5,-zH),(.5,.5,-zH),(-.5,.5,-zH),(-.5,-.5,zH),(.5,-.5,zH),(.5,.5,zH),(-.5,.5,zH)]
        E=[(0,1),(1,2),(2,3),(3,0),(4,5),(5,6),(6,7),(7,4),(0,4),(1,5),(2,6),(3,7)]

        # grid on 3 faces (bottom/back/left)
        n=6; G=[]
        for i in range(n+1):
            t=i/n; x=-.5+t; y=-.5+t; z=-zH+2*zH*t
            G += [((-.5,y,-zH),(.5,y,-zH)), ((x,-.5,-zH),(x,.5,-zH)),
                  ((-.5,.5,z),(.5,.5,z)), ((x,.5,-zH),(x,.5,zH)),
                  ((-.5,-.5,z),(-.5,.5,z)), ((-.5,y,-zH),(-.5,y,zH))]

        # project samples for autoscale
        S=[]
        proj=lambda pt: s.P(*s.R(*pt))
        for pt in C: S.append(proj(pt))
        for a,b in G: S += [proj(a),proj(b)]
        RW=[s.W(*p) for p in s.pts]
        for pt in RW: S.append(proj(pt))
        xs=[u for u,_,_ in S]; ys=[v for _,v,_ in S]
        mnx,mxx,mny,mxy=min(xs),max(xs),min(ys),max(ys)
        rx,ry=max(mxx-mnx,1e-9), max(mxy-mny,1e-9)
        m=34.0; W=max(s.width()-2*m,1.0); H=max(s.height()-2*m,1.0)
        sc=min(W/rx,H/ry)*s.zoom; cx,cy=(mnx+mxx)/2,(mny+mxy)/2; ctr=QPointF(s.width()/2,s.height()/2)
        toS=lambda u,v: QPointF((u-cx)*sc+ctr.x()+s.pan.x(), (v-cy)*sc+ctr.y()+s.pan.y())

        # draw grid
        qp.setPen(QPen(Qt.lightGray,1,Qt.DotLine))
        for a,b in G:
            u1,v1,_=proj(a); u2,v2,_=proj(b)
            qp.drawLine(toS(u1,v1), toS(u2,v2))

        # cube edges
        qp.setPen(QPen(Qt.gray,2))
        for i,j in E:
            u1,v1,_=proj(C[i]); u2,v2,_=proj(C[j])
            qp.drawLine(toS(u1,v1), toS(u2,v2))

        # axes from lower-left-bottom corner
        O=(-.5,-.5,-zH); X=(.5,-.5,-zH); Y=(-.5,.5,-zH); Z=(-.5,-.5,zH)
        qp.setPen(QPen(Qt.black,2))
        for a,b in [(O,X),(O,Y),(O,Z)]:
            u1,v1,_=proj(a); u2,v2,_=proj(b)
            qp.drawLine(toS(u1,v1), toS(u2,v2))

        # ticks (4) + labels
        qp.setPen(QPen(Qt.black,1)); qp.setFont(QFont("Segoe UI",9))
        mnx,mxx,mny,mxy,mnz,mxz=s.b
        def ticks(axis, A, B, v0, v1, off:QPointF):
            for t in (0,1/3,2/3,1):
                pt=(A[0]+(B[0]-A[0])*t, A[1]+(B[1]-A[1])*t, A[2]+(B[2]-A[2])*t)
                u,v,_=proj(pt); sp=toS(u,v)
                qp.drawLine(sp, sp+QPointF(0,6))
                val=v0+(v1-v0)*t
                lab=(f"{val:.4f}" if axis!="z" else f"{val:.2f}")
                qp.drawText(sp+off, lab)
        ticks("x",O,X,mnx,mxx,QPointF(4,14))
        ticks("y",O,Y,mny,mxy,QPointF(6,14))
        ticks("z",O,Z,mnz,mxz,QPointF(6,14))

        u,v,_=proj(X); qp.drawText(toS(u,v)+QPointF(10,4),"Boylam")
        u,v,_=proj(Y); qp.drawText(toS(u,v)+QPointF(10,4),"Enlem")
        u,v,_=proj(Z); qp.drawText(toS(u,v)+QPointF(10,4),"İrtifa")

        # route
        R2=[toS(*proj(pt)[:2]) for pt in RW]
        qp.setPen(QPen(Qt.blue,2)); 
        for i in range(len(R2)-1): qp.drawLine(R2[i],R2[i+1])
        qp.setPen(QPen(Qt.blue)); qp.setBrush(QBrush(Qt.blue))
        for sp in R2: qp.drawEllipse(QRectF(sp.x()-2.2,sp.y()-2.2,4.4,4.4))
        sp,ep=R2[0],R2[-1]
        qp.setPen(QPen(Qt.darkGreen)); qp.setBrush(QBrush(Qt.darkGreen)); qp.drawEllipse(QRectF(sp.x()-4,sp.y()-4,8,8))
        qp.setPen(QPen(Qt.red)); qp.setBrush(QBrush(Qt.red)); qp.drawEllipse(QRectF(ep.x()-4,ep.y()-4,8,8))

        qp.setPen(QPen(Qt.black))
        qp.drawText(QPointF(10,20), f"Yaw={s.yaw:.1f} Pitch={s.pitch:.1f} Zoom={s.zoom:.2f} ZGain={s.zg:.2f}")
        qp.end()

class Win(QMainWindow):
    def __init__(w):
        super().__init__(); w.setWindowTitle("Uçuş Log Görüntüleyici (kısa)"); w.resize(1300,820)
        w.c=Canvas(); w.url=QLineEdit(API); w.cb=QComboBox(); w.cb.setEditable(True)
        w.b1=QPushButton("Uçuşları Listele"); w.b2=QPushButton("Seçileni Yükle"); w.b3=QPushButton("Reset View")
        w.zl=QLabel("Z Gain: 1.50"); w.z=QSlider(Qt.Horizontal); w.z.setRange(50,400); w.z.setValue(150)
        w.info=QLabel("Sol=Rotate | Sağ=Pan | Wheel=Zoom"); w.info.setTextInteractionFlags(Qt.TextSelectableByMouse)
        w.t=QTableWidget(0,6); w.t.setHorizontalHeaderLabels(["snapshot","zaman_farki","lat","lon","alt","hiz"])
        w.t.horizontalHeader().setStretchLastSection(True)

        root=QWidget(); w.setCentralWidget(root); lay=QVBoxLayout(root)
        top=QGroupBox("Sorgu"); g=QGridLayout(top)
        g.addWidget(QLabel("Sunucu URL:"),0,0); g.addWidget(w.url,0,1,1,7)
        g.addWidget(QLabel("Takım/Uçuş:"),1,0); g.addWidget(w.cb,1,1,1,2)
        g.addWidget(w.b1,1,3); g.addWidget(w.b2,1,4); g.addWidget(w.b3,1,5)
        g.addWidget(w.zl,1,6); g.addWidget(w.z,1,7); g.addWidget(w.info,2,0,1,8)
        lay.addWidget(top); lay.addWidget(w.c,6); lay.addWidget(w.t,4)

        w.b1.clicked.connect(w.refresh); w.b2.clicked.connect(w.load_one); w.b3.clicked.connect(w.c.reset)
        w.z.valueChanged.connect(lambda v:(w.zl.setText(f"Z Gain: {v/100:.2f}"), w.c.set_zg(v/100)))
        w.refresh()

    def base(w): return w.url.text().strip().rstrip("/")
    def refresh(w):
        try:
            ids=requests.get(w.base()+"/api/flights",timeout=10).json().get("flight_ids",[])
            w.cb.clear(); w.cb.addItems([str(x) for x in ids])
        except Exception as e:
            QMessageBox.critical(w,"Hata",f"Uçuş listesi alınamadı:\n{e}")

    def fill(w,pts):
        w.t.setRowCount(0)
        for r,p in enumerate(pts):
            w.t.insertRow(r)
            for c,k in enumerate(["snapshot","zaman_farki","lat","lon","alt","hiz"]):
                it=QTableWidgetItem(fmt(p.get(k))); 
                if c in (0,1): it.setTextAlignment(Qt.AlignRight|Qt.AlignVCenter)
                w.t.setItem(r,c,it)

    def load_one(w):
        fid=w.cb.currentText().strip()
        if not fid: return QMessageBox.warning(w,"Uyarı","ID seç.")
        try:
            r=requests.post(w.base()+"/api/flight",json={"flight_id":fid},timeout=20)
            if r.status_code==404: w.c.set_points([]); w.fill([]); return QMessageBox.warning(w,"Bulunamadı",fid)
            d=r.json(); pts=d.get("points",[])
            w.c.set_points(pts); w.fill(pts)
        except Exception as e:
            QMessageBox.critical(w,"Hata",f"Sorgu başarısız:\n{e}")

def main():
    a=QApplication(sys.argv); w=Win(); w.show(); sys.exit(a.exec())

if __name__=="__main__": main()
