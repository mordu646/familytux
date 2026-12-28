# Getting started

🇩🇪 [Deutsche Version](anleitung.de.md) · [Back to the overview](../README.md)

This guide expects no previous knowledge. You need about half an hour and both PCs on the same Wi-Fi or network.

## Which PC is which?

| | Your PC | The other PC |
|---|---|---|
| Who uses it? | you | your child or your grandma, for example |
| What does FamilyTux do there? | It is the control centre: you look after everything from here. | Almost nothing. It only shows a small bright window with explanations, and the time left for a child. |
| Which button is the right one? | **Add PC** | **Pair** |

Both PCs run Fedora Workstation. On both you need the password of an account with administrator rights. That is usually the account created when Fedora was set up.

## 1. Install FamilyTux on your PC

Open the app **Terminal**. You type commands there and send them with the Enter key. <kbd>Ctrl</kbd>+<kbd>Shift</kbd>+<kbd>V</kbd> pastes them.

When it asks for the password, you see nothing while typing, not even dots. That is normal.

**Somebody gave you a file ending in `.rpm`?** Save it in your Downloads folder. Then:

```bash
sudo dnf install ~/Downloads/familytux-*.rpm
```

If it says "No such file or directory", the file is somewhere else. This command looks for it and shows you the place:

```bash
find ~ -name "familytux-*.rpm"
```

Put that place after `sudo dnf install`.

**You have no file?** Then use the four lines under [Install](../README.md#install).

After that, open **FamilyTux** from the app menu (press the key with the logo and type "FamilyTux").

## 2. Invite the other PC

You can do this while the other PC is still installing updates. The invitation is valid for seven days.

1. On your PC, click **Add PC**, then **Invite a new PC …**.
2. **Name:** make one up, for example "Kids' PC". It does not have to match the name of the device and only appears in your list.
3. **Group:** leave it empty. You only need it once you have many PCs and want to filter them.
4. Click **Save file …** and take the file to the other PC, for example on a USB stick.

The first time, Fedora may ask for your password because a tool that builds the file is still missing.

## 3. Pair on the other PC

1. Double-click the file and click **Install**. If nothing opens, use the terminal: type `sudo dnf install`, a space, then drag the file into the terminal with the mouse and press Enter.
2. Open FamilyTux and click **Pair …**. The password is the one of an administrator on **this** PC.
3. Both PCs now show a number. If it is the same, click **Yes, pair** on **your** PC. If it differs, click No.

FamilyTux has to be open on both PCs.

## 4. Screen time for a child

After pairing, FamilyTux asks whether this is a child's PC. If you choose **Yes, set up**, it is about the **child's** account, not yours:

- **Does the child already have an account of its own?** Then choose it.
- **Not yet?** Choose **Create a new account** and enter the child's name and a new password. The child logs in with it from now on.

Your own account on that PC stays as it is. It never has a time limit.

FamilyTux then shows you what the child does not have yet: programs installed only for your account, and games such as Prism Launcher or Steam. Tick what the child should get. Sign-ins only come along if you turn that on separately, because the child then plays with **your** account. Later you find this in the **Time** tab under **Programs and games for the child …**.

At first, 90 minutes a day are allowed. You change that in the **Time** tab. There you can also set a **PIN** that lets a parent add 15 minutes right at the child's PC.

## 5. What the child sees

After logging in, a small bright window opens with the time left and answers to the most important questions.

- **15 more minutes, please** sends you a question. You answer yes or no on your PC, FamilyTux has to be open for that.
- A warning appears five minutes and one minute before the end. With a PIN, two more minutes remain to type it.
- When you look at the screen with the eye, an orange sign lights up there at the top right. Explain it to the child once.
- **Call parents** rings on your PC.

## 6. Helping and calling

Click the PC in the overview. On the left there are three buttons for this:

- **Eye:** you see the screen of the other PC. If you click **Control** at the top of the window, you also move the mouse and type there. The other PC then says in plain sight that it is being controlled, and **Stop** ends it there at once. **View only** gives mouse and keyboard back.
- **Telephone receiver:** the other PC rings. Only when somebody clicks **Accept** there, camera and microphone turn on, on both sides. The red receiver hangs up, and then both are off again. FamilyTux needs version 0.11 or later on both PCs for this.
- **Terminal:** the window looks like the terminal of your own PC, but everything in it happens on the **other** one. The first line says so, too. `exit` takes you back. You do not need it for everyday use.

## If something goes wrong

| What you see | What helps |
|---|---|
| The other PC is not found | Are both on the same network, with FamilyTux open on both? A guest Wi-Fi keeps devices apart. |
| The child has no time limit | Is it logged in with **its own** account? No rule applies to an account with administrator rights. |
| Something new is missing on the other PC after updating FamilyTux | Install the same version there. |
| No picture when viewing the screen | Somebody has to be logged in on the other PC. If the window shows a message, send it as an [issue](https://github.com/mordu646/familytux/issues). |
| No picture or sound in a call | Does the PC have a camera and a microphone that work in other programs, too? For some MacBooks, Linux lacks the driver. The call works anyway, just without the missing part. |
| Letters such as ü are missing while controlling | The other PC is set to a keyboard that does not have them. Choose yours there under Settings, Keyboard. |
| You cannot get at anything any more | The app menu on the child's PC has the emergency off of **Hearthguard**. With an administrator's password it lifts all locks. |

## Getting rid of it

1. On your PC, open the page of the other PC, click the trash can on the left, then **Unpair**. This lifts all locks and deletes FamilyTux's account there.
2. Then on both PCs: `sudo dnf remove familytux`

The child's account and files are kept.
