import numpy as np
from experiment import BASELINE_OFFSET, estimate, move

# Flat synthetic column; positive eastward normal. The simulated θw-gradient
# maxima are separated by 20 km, with a matching trough and a 10 m wind shift.
line = np.column_stack((np.zeros(60), np.linspace(50,52,60)))
normal = np.repeat([[1.,0.]],len(line),axis=0)
x = lambda pts: pts[:,0] * 111.32 * np.cos(np.deg2rad(pts[:,1]))
const = lambda v: lambda pts: np.full(len(pts),v)
peak = lambda at: lambda pts: .035 * np.exp(-((x(pts)-at)/19.)**2)
g = [(peak(0),const(0)),(peak(20),const(0))]
p = lambda pts: 1006. - 2. * np.exp(-((x(pts)-38.)/20.)**2)
u = lambda pts: 4. - 3. * np.tanh((x(pts)-38.)/18.)
sample=lambda f,pts: f(pts)
good = (g,sample,const(100000),p,u,const(0),const(0))
def result(*args):
 return estimate(line,normal,*args)
d,v=result(*good)
assert v.all() and np.allclose(d,20*np.log(1000/850)/np.log(925/850),atol=.2)
assert np.allclose(x(move(line,normal,d)),d)
# The sign of a westward-with-depth/maxima tilt is not consistent with this
# warm-front projection. A flat pressure field and 10 m divergence are not support.
for bad in (([(peak(0),const(0)),(peak(-10),const(0))],*good[1:]),
            (*good[:2],const(91500),*good[3:]),
            (*good[:3],const(1006),*good[4:]),
            (*good[:4],lambda pts:-u(pts),*good[5:]),
            (*good[:6],lambda pts: np.where(x(pts)>38,160.,0.)),
            (*good[:6],const(650.)),
            (*good[:4],None,*good[5:])):
 trial,valid=result(*bad)
 assert not valid.any() and np.array_equal(trial,np.full(len(line),BASELINE_OFFSET))
print("one physically supported projection; seven negative controls")
