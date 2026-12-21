Output assets/demo.gif

Set Shell "bash"
Set FontSize 14
Set Width 1100
Set Height 700
Set Padding 20
Set TypingSpeed 35ms

Hide
Type "./scripts/make_demo_repo.sh"
Enter
Sleep 1s
Type "cd /tmp/scarfile-demo && export PS1='$ ' && clear"
Enter
Sleep 500ms
Show

Type "# 1. Scan git history and anchor scars to Tree-sitter AST symbols"
Enter
Sleep 400ms
Type "scarfile scan"
Enter
Sleep 2500ms

Type "# 2. Check where refresh_session currently lives"
Enter
Sleep 300ms
Type "grep -n 'def refresh_session' auth/session.py"
Enter
Sleep 1200ms

Type "# 3. Shift refresh_session down 15 lines and edit its body"
Enter
Sleep 300ms
Type `python3 -c 'p="auth/session.py"; s=open(p).read(); open(p,"w").write("\n".join(f"# padding {i}" for i in range(1,16)) + "\n" + s.replace("return dict(record)", "return record"))'`
Enter
Sleep 1000ms
Type "grep -n 'def refresh_session' auth/session.py"
Enter
Sleep 1200ms

Type "# 4. Stage the change and run scarfile check --staged"
Enter
Sleep 300ms
Type "git add auth/session.py && scarfile check --staged"
Enter
Sleep 4500ms
