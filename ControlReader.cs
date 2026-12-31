using System;
using System.Collections.Generic;
using System.Linq;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.RegularExpressions;
using System.Web.Script.Serialization;
using System.Windows.Automation;

class ControlReader {
    [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] static extern bool SetProcessDPIAware();
    [DllImport("user32.dll")] static extern int GetClassName(IntPtr hwnd,StringBuilder name,int max);
    [DllImport("user32.dll")] static extern bool IsIconic(IntPtr hwnd);
    static string Identity(AutomationElement el) {
        return el.Current.ProcessId + "/" + String.Join(".",el.GetRuntimeId());
    }
    static string Document(AutomationElement doc) {
        if(doc.Current.IsOffscreen || doc.Current.BoundingRectangle.IsEmpty)return "";
        using(var hash=System.Security.Cryptography.SHA256.Create()) {
            return Convert.ToBase64String(hash.ComputeHash(Encoding.UTF8.GetBytes(Identity(doc)+"|"+doc.Current.Name)));
        }
    }
    class Node {
        public string identity;
        public int id;
        public string role,name;
        public bool visible,enabled,selected,filled;
        public int x,y,height;
    }

    // Chromium exposes many clickable HTML cards as unnamed Groups with text children.
    static readonly Regex Chosen=new Regex(@"(?:^|[\s_-])(?:selected|checked|active|chosen|picked|on|sel|checkedItem|isSelected|isChecked)(?:$|[\s_-])",RegexOptions.IgnoreCase);
    static readonly Regex CardLabel=new Regex(@"^(?:[(（][A-Ha-hＡ-Ｈａ-ｈ][)）]\s*.+|[A-Ha-hＡ-Ｈａ-ｈ][.．、:：)）\s]+.+|[A-HＡ-Ｈ][\u3400-\u9fff].*|[√✓✔×✗✕Xx\s]*(?:正确|错误))$");
    static bool IsNext(string name) {
        return Regex.IsMatch(name,@"^(?:下\s*一?\s*[题題]|Next(?:\s+question)?)\s*[→›»>》➜]?$",RegexOptions.IgnoreCase);
    }
    static string CardName(AutomationElement el) {
        var cur=el.Current;
        object invoke;
        if(!el.TryGetCurrentPattern(InvokePattern.Pattern,out invoke))return "";
        string name=cur.Name.Trim();
        if(cur.ControlType==ControlType.Group) {
            var children=el.FindAll(TreeScope.Descendants,Condition.TrueCondition);
            if(children.Count>16)return "";
            var parts=new List<string>();
            foreach(AutomationElement child in children) {
                var t=child.Current.ControlType;
                if(t==ControlType.Text)parts.Add(child.Current.Name.Trim());
                else if(t==ControlType.Group && object.Equals(child.GetCurrentPropertyValue(AutomationElement.IsInvokePatternAvailableProperty),true))return "";
                else if(t!=ControlType.Group && t!=ControlType.Image)return "";
            }
            if(parts.Count>0)name=String.Join(" ",parts).Trim();
        }
        return name.Length<1000 && (CardLabel.IsMatch(name) || IsNext(name))?name:"";
    }

    static bool IsSelected(AutomationElement el) {
        object pattern;
        if(el.TryGetCurrentPattern(SelectionItemPattern.Pattern,out pattern))
            return ((SelectionItemPattern)pattern).Current.IsSelected;
        if(el.TryGetCurrentPattern(TogglePattern.Pattern,out pattern))
            return ((TogglePattern)pattern).Current.ToggleState==ToggleState.On;
        return false;
    }

    internal static int WriteVerified(ValuePattern pattern,string value) {
        if(pattern.Current.IsReadOnly || !String.IsNullOrEmpty(pattern.Current.Value))return 9;
        pattern.SetValue(value);
        System.Threading.Thread.Sleep(140);
        return pattern.Current.Value.Replace("\r\n","\n")==value.Replace("\r\n","\n") ? 0 : 10;
    }

    [DllImport("user32.dll",CharSet=CharSet.Unicode,EntryPoint="SendMessageTimeoutW")]
    static extern IntPtr SendText(IntPtr h,uint message,IntPtr length,string text,uint flags,uint ms,out IntPtr result);
    [DllImport("user32.dll",CharSet=CharSet.Unicode,EntryPoint="SendMessageTimeoutW")]
    static extern IntPtr GetText(IntPtr h,uint message,IntPtr length,StringBuilder text,uint flags,uint ms,out IntPtr result);
    [DllImport("user32.dll")] static extern int GetWindowLong(IntPtr hwnd,int index);
    [DllImport("user32.dll")] static extern bool IsChild(IntPtr parent,IntPtr child);
    static IntPtr NativeEdit(IntPtr parent,AutomationElement el) {
        var h=new IntPtr(el.Current.NativeWindowHandle);
        var cls=new StringBuilder(128);
        if(h==IntPtr.Zero || !IsChild(parent,h) || GetClassName(h,cls,128)==0)return IntPtr.Zero;
        string name=cls.ToString();
        if(name!="Edit" && !name.StartsWith("WindowsForms10.EDIT."))return IntPtr.Zero;
        if((GetWindowLong(h,-16)&(0x20|0x800))!=0 || el.Current.IsPassword)return IntPtr.Zero;
        return h;
    }
    static string ReadNative(IntPtr h) {
        var text=new StringBuilder(8192);
        IntPtr n;
        if(GetText(h,13,new IntPtr(text.Capacity),text,2,800,out n)==IntPtr.Zero)throw new InvalidOperationException();
        return text.ToString();
    }
    internal static int WriteNative(IntPtr parent,AutomationElement el,string value) {
        var h=NativeEdit(parent,el);
        if(h==IntPtr.Zero || ReadNative(h)!="")return 9;
        IntPtr ok;
        string text=value.Replace("\r\n","\n").Replace("\n","\r\n");
        if(SendText(h,12,IntPtr.Zero,text,2,1200,out ok)==IntPtr.Zero || ok==IntPtr.Zero)return 10;
        return ReadNative(h)==text?0:10;
    }

    static int Main(string[] args) {
        for(int attempt=0; ; attempt++) {
            bool preparing=true;
            try {
                return Execute(args,ref preparing);
            } catch(Exception e) {
                Console.Error.WriteLine(e.GetType().Name);
                // Retry only stale reads. Never repeat an action once execution begins.
                if(!preparing || attempt>=2 || !(e is ElementNotAvailableException || e is COMException))return 8;
                System.Threading.Thread.Sleep(100*(attempt+1));
            }
        }
    }
    static int Execute(string[] args,ref bool preparing) {
            SetProcessDPIAware();
            Console.OutputEncoding=new UTF8Encoding(false);
            var handle=new IntPtr(long.Parse(args[0]));
            var root=AutomationElement.FromHandle(handle);
            var cls=new StringBuilder(128);
            GetClassName(handle,cls,128);
            bool web=cls.ToString().StartsWith("Chrome_WidgetWin");
            if(web) {
                var docs=root.FindAll(TreeScope.Descendants,new PropertyCondition(AutomationElement.ControlTypeProperty,ControlType.Document));
                var area=0.0;
                AutomationElement doc=null;
                foreach(AutomationElement d in docs) {
                    var rect=d.Current.BoundingRectangle;
                    if(!d.Current.IsOffscreen && !rect.IsEmpty && rect.Width*rect.Height>area) {
                        doc=d;area=rect.Width*rect.Height;
                    }
                }
                if(doc==null)return 3;
                root=doc;
            }
            var nodes=new List<Node>();
            var elements=new List<AutomationElement>();
            var types=new[]{ControlType.RadioButton,ControlType.CheckBox,ControlType.Button,ControlType.Text,ControlType.Edit,ControlType.Document};
            if(web)types=types.Concat(new[]{ControlType.Group}).ToArray();
            var cond=new OrCondition(types.Select(t=>(Condition)new PropertyCondition(AutomationElement.ControlTypeProperty,t)).ToArray());
            // Capture transient labels together, so a live clock or counter cannot
            // invalidate a text element between FindAll and reading its name.
            var cache=new CacheRequest();
            cache.Add(AutomationElement.ControlTypeProperty);
            cache.Add(AutomationElement.NameProperty);
            cache.Add(AutomationElement.ClassNameProperty);
            cache.Add(AutomationElement.IsInvokePatternAvailableProperty);
            cache.Add(AutomationElement.IsPasswordProperty);
            cache.Add(AutomationElement.IsOffscreenProperty);
            cache.Add(AutomationElement.BoundingRectangleProperty);
            cache.Add(AutomationElement.IsEnabledProperty);
            AutomationElementCollection matches;
            using(cache.Activate())matches=root.FindAll(TreeScope.Descendants,cond);
            if(matches.Count>3500)return 4;
            foreach(AutomationElement el in matches) {
                var cur=el.Cached;
                if(cur.IsPassword)continue;
                var name=cur.Name.Trim();
                if(cur.ControlType==ControlType.Group) {
                    if(!object.Equals(el.GetCachedPropertyValue(AutomationElement.IsInvokePatternAvailableProperty),true))continue;
                    name=CardName(el);
                    if(name=="")continue;
                }
                if(name.Length>2500 || (name.Length==0 && cur.ControlType!=ControlType.Edit && cur.ControlType!=ControlType.Document))continue;
                var rect=cur.BoundingRectangle;
                var role=cur.ControlType.ProgrammaticName.Substring(12);
                if(role=="Document") {
                    if(NativeEdit(handle,el)==IntPtr.Zero)continue;
                    role="Edit";
                }
                if(role=="Group" && IsNext(name))role="Button";
                object toggle;
                if(web && role=="Button" && el.TryGetCurrentPattern(TogglePattern.Pattern,out toggle))
                    role="ChoiceToggle";
                bool selected=(role=="ChoiceToggle" || role=="CheckBox" || role=="RadioButton") && IsSelected(el);
                if(web && (role=="Group" || (role=="Button" && CardLabel.IsMatch(name) && CardName(el)!=""))) {
                    role="ChoiceInvoke";
                    selected=Chosen.IsMatch(cur.ClassName);
                }
                bool filled=false;
                if(role=="Edit") {
                    object val;
                    if(el.TryGetCurrentPattern(ValuePattern.Pattern,out val)) {
                        var state=((ValuePattern)val).Current;
                        if(state.IsReadOnly)continue;
                        filled=!String.IsNullOrEmpty(state.Value);
                    } else {
                        var h=NativeEdit(handle,el);
                        if(h==IntPtr.Zero)continue;
                        filled=ReadNative(h)!="";
                    }
                }
                nodes.Add(new Node { identity=web && role!="Text"?Identity(el):null, filled=filled,id=elements.Count, role=role,name=name,selected=selected,enabled=cur.IsEnabled,
                    visible=!cur.IsOffscreen,height=rect.IsEmpty?0:(int)rect.Height,x=rect.IsEmpty?0:(int)rect.X,y=rect.IsEmpty?0:(int)rect.Y });
                elements.Add(el);
            }
            var json=new JavaScriptSerializer();
            var document=web && !IsIconic(handle)?Document(root):"";
            if(args.Length==1) {
                Console.Write(json.Serialize(new {web=web,nodes=nodes,document=document}));
                return 0;
            }
            preparing=false;
            var idx=int.Parse(args[1]);
            var target=nodes[idx];
            var expected=Encoding.UTF8.GetString(Convert.FromBase64String(Console.ReadLine()));
            bool next=target.role=="Button" && IsNext(expected);
            bool background=args.Length==5;
            Func<bool> allowed=()=>background
                ? web && document!="" && args[3]==document && !IsIconic(handle) && Document(root)==document
                    && (target.role!="Button" || next) && Identity(elements[idx])==args[4]
                : args.Length==3 && GetForegroundWindow()==handle;
            if(target.role!=args[2] || !target.enabled || target.name!=expected || !allowed())return 5;
            var control=elements[idx];
            if(next) {
                object invoke;
                if(!control.TryGetCurrentPattern(InvokePattern.Pattern,out invoke))return 7;
                string live=control.Current.ControlType==ControlType.Group?CardName(control):control.Current.Name.Trim();
                if(live!=expected || !control.Current.IsEnabled || !allowed())return 5;
                ((InvokePattern)invoke).Invoke();
                return 0;
            }
            if(target.role=="ChoiceInvoke") {
                object invoke;
                if(target.selected || !control.TryGetCurrentPattern(InvokePattern.Pattern,out invoke))return 5;
                if(CardName(control)!=expected || !control.Current.IsEnabled ||
                   Chosen.IsMatch(control.Current.ClassName) || !allowed())return 5;
                ((InvokePattern)invoke).Invoke();
                return 0;
            }
            if(target.role=="Edit") {
                var value=Encoding.UTF8.GetString(Convert.FromBase64String(Console.ReadLine()));
                if(value.Length==0 || value.Length>4000 || target.filled || control.Current.IsPassword)return 9;
                object valuePattern;
                if(!control.TryGetCurrentPattern(ValuePattern.Pattern,out valuePattern)) {
                    if(GetForegroundWindow()!=handle)return 5;
                    return WriteNative(handle,control,value);
                }
                var pattern=(ValuePattern)valuePattern;
                if(pattern.Current.IsReadOnly || !String.IsNullOrEmpty(pattern.Current.Value))return 9;
                object scroll;
                if(!background && control.TryGetCurrentPattern(ScrollItemPattern.Pattern,out scroll))
                    ((ScrollItemPattern)scroll).ScrollIntoView();
                if(!allowed() || control.Current.Name.Trim()!=expected || control.Current.IsPassword ||
                   !String.IsNullOrEmpty(pattern.Current.Value))return 5;
                return WriteVerified(pattern,value);
            }
            if(target.role!="RadioButton" && target.role!="CheckBox" && target.role!="ChoiceToggle")return 6;
            if(target.selected)return 0;
            object p;
            if(!background && control.TryGetCurrentPattern(ScrollItemPattern.Pattern,out p))
                ((ScrollItemPattern)p).ScrollIntoView();
            if(control.Current.Name.Trim()!=expected || !allowed())return 5;
            if(IsSelected(control))return 0;
            if(target.role=="RadioButton" && control.TryGetCurrentPattern(SelectionItemPattern.Pattern,out p))
                ((SelectionItemPattern)p).Select();
            else if((target.role=="CheckBox" || target.role=="ChoiceToggle") && control.TryGetCurrentPattern(TogglePattern.Pattern,out p))
                ((TogglePattern)p).Toggle();
            else if(control.TryGetCurrentPattern(InvokePattern.Pattern,out p))
                ((InvokePattern)p).Invoke();
            else return 7;
            return 0;

    }
}
