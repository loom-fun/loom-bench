"""Evaluate a pure generated retry-delay function without file/network capabilities."""
import ast,json,sys,resource
resource.setrlimit(resource.RLIMIT_CPU,(2,2));resource.setrlimit(resource.RLIMIT_AS,(128*1024**2,128*1024**2))
try:
 code=json.load(sys.stdin)['code'].strip()
 if code.startswith('```'):code='\n'.join(code.splitlines()[1:-1])
 tree=ast.parse(code)
 assert len(tree.body)==1 and isinstance(tree.body[0],ast.FunctionDef) and tree.body[0].name=='retry_delay'
 assert not tree.body[0].decorator_list
 banned=(ast.Import,ast.ImportFrom,ast.Attribute,ast.Global,ast.Nonlocal,ast.ClassDef,ast.AsyncFunctionDef)
 allowed={'min':min,'max':max,'ValueError':ValueError,'TypeError':TypeError,'int':int,'float':float,'isinstance':isinstance,'bool':bool,'abs':abs,'len':len,'range':range}
 for node in ast.walk(tree):
  assert not isinstance(node,banned)
  if isinstance(node,ast.Name):assert not node.id.startswith('__')
  if isinstance(node,ast.Call):assert isinstance(node.func,ast.Name) and node.func.id in set(allowed)|{'retry_delay'}
 ns={'__builtins__':allowed};exec(compile(tree,'<generated>','exec'),ns);fn=ns['retry_delay'];passed=[]
 for args,expected in [((0,250,2000),250),((1,250,2000),500),((3,250,2000),2000),((9,250,2000),2000),((0,400,100),100),((2,0.5,5),2.0)]:passed.append(fn(*args)==expected)
 for args in [(-1,250,2000),(0,0,2000),(0,250,0)]:
  try:fn(*args);passed.append(False)
  except ValueError:passed.append(True)
 print(json.dumps(dict(passed=all(passed),passed_tests=sum(passed),total_tests=len(passed))))
except Exception as e:print(json.dumps(dict(passed=False,error=type(e).__name__+': '+str(e))))
