# Getting started

🇩🇪 [Deutsche Version](anleitung.de.md) · [Back to the overview](../README.md)

This guide expects no previous knowledge. You need about half an hour and both PCs on the same Wi-Fi or network.

## Which PC is which?

| | Your PC | The other PC |
|---|---|---|
| Who uses it? | you | your child or your grandma, for example |
| What does FamilyTux do there? | It is the control centre: you look after everything from here. | Almost nothing. There is only a small program of its own there: a bright window with explanations, and the time left for a child. |
| Which button is the right one? | **Add PC** | **Pair** |

Both PCs run Fedora Workstation. On both you need the password of an account with administrator rights. That is usually the account created when Fedora was set up.

## 1. Install FamilyTux on your PC

You only do this on **your** PC. FamilyTux takes care of the other one itself, with every new version, too.

Open the app **Terminal**. You type commands there and send them with the Enter key. <kbd>Ctrl</kbd>+<kbd>Shift</kbd>+<kbd>V</kbd> pastes them.

When it asks for the password, you see nothing while typing, not even dots. That is normal.

Enter these two lines one after the other. The first adds the place FamilyTux comes from:

```bash
sudo dnf copr enable mordu/familytux
```

Fedora asks up to two questions:

- **Is this ok?** Fedora points out that the package does not come from Fedora itself. Type **y** and press Enter
- **Enter your choice [1-4, default 4]:** this is about whether packages from there may replace others. Just press Enter

The second installs it:

```bash
sudo dnf install familytux
```

Here Fedora asks whether to install it and, the first time, whether to accept the key (**OpenPGP**) it checks the packages with. Answer **y** both times.

That is it. From now on, new versions arrive with your PC's normal updates. If you had installed FamilyTux from a file before, the first line is enough.

After that, open **FamilyTux** from the app menu (press the key with the logo and type "FamilyTux").

All pictures in this guide show a demo with made-up PCs and people.

## 2. Invite the other PC

You can do this while the other PC is still installing updates. The invitation is valid for seven days.

1. On your PC, click **Add PC**, then **Invite a new PC …**.
2. **Name:** make one up, for example "Kids' PC". It does not have to match the name of the device and only appears in your list.
3. **Group:** leave it empty. You only need it once you have many PCs and want to filter them.
4. Click **Save file …** and take the file to the other PC, for example on a USB stick.

![Left: enter a name and save the file. Right: the three next steps](screenshots/invite.png)

The first time, Fedora may ask for your password because a tool that builds the file is still missing.

## 3. Pair on the other PC

Use the file from step 2, not the one from your own PC. If you open it on your PC by mistake, Fedora says that it conflicts with FamilyTux, and nothing happens.

1. Double-click the file and click **Install**. If nothing opens, use the terminal: type `sudo dnf install`, a space, then drag the file into the terminal with the mouse and press Enter.
2. Open FamilyTux and click **Pair …**. The password is the one of an administrator on **this** PC.

   <img src="screenshots/other.png" width="300" alt="FamilyTux on the other PC with the Pair button">

3. Both PCs now show a number. If it is the same, click **Yes, pair** on **your** PC. If it differs, click No.

   ![Left: the number on the other PC. Right: the same number on yours](screenshots/numbers.png)

FamilyTux has to be open on both PCs.

## 4. Screen time for a child

After pairing, FamilyTux asks who uses the PC and what you are called there. Click a suggestion such as "Dad" or type your own. The other PC then says **Call Dad**, for example. You can change it later in the PC's **Overview** under **Who uses this PC?**.

<img src="screenshots/who.png" width="420" alt="Who uses the PC, how old is the child and what are you called there">

If your parents, grandparents, partner, a friend or someone else uses it, you are done here. There is no screen time for them, and a no always counts. Carry on with [step 6](#6-helping-and-calling).

If you chose **A child**, it is now about the **child's** account, not yours:

- **Does the child already have an account of its own?** Then choose it.
- **Not yet?** Choose **Create a new account** and enter the child's name and a new password. The child logs in with it from now on.

Below that you choose **how old** the child is. This decides whether it can say no when you control its PC or call, see [step 6](#6-helping-and-calling).

<img src="screenshots/account.png" width="420" alt="Choosing the child's account and age">

Your own account on that PC stays as it is. It never has a time limit.

FamilyTux then shows you what the child does not have yet: programs installed only for your account, and games such as Prism Launcher or Steam. Tick what the child should get. Sign-ins only come along if you turn that on separately, because the child then plays with **your** account. Later you find this in the **Rules** tab under **Programs and games for the child …**.

At first, 90 minutes a day are allowed. You change that in the **Rules** tab. There you can also set a **PIN** that lets a parent add 15 minutes right at the child's PC.

![The Rules tab: time left, buttons for more time and the child's request](screenshots/time.png)

### Blocking websites and programs

This only exists for children **under 18** and only in their account. From 18 on nothing is blocked. In the **Rules** tab, under **Websites and programs**, click what you want to change. Every change applies at once, there is nothing to save.

**Websites:** you have three choices.

- **All websites are open:** this is how it starts.
- **All except those on the list:** you block individual sites. Click a suggestion such as "youtube.com", or type an address and press Enter.
- **Only those on the list:** everything else stays closed. This suits younger children. If pictures are missing on an allowed site, they come from another address. It is then listed under **Recently blocked**, where you click **Allow**.

<img src="screenshots/sites.png" width="380" alt="Websites: three choices, the list and what was blocked recently">

**Keywords:** if such a word is in the **name** of a website, it stays closed and you are told right away. Type a word and press Enter, or click **Usual words for adult sites**. If it ever hits a harmless site, click **Allow** under **Recently blocked**. Only the name of the site is checked, not what is on it and not what somebody writes.

**Programs:** switch off what the child should not open. It disappears from the child's app menu. If it is running, it closes at once, so say something first. With **New programs only after you allow them**, whatever is added later stays closed.

<img src="screenshots/apps.png" width="380" alt="Programs, each with a switch">

If the child tries to open something blocked, it reads this message:

<img src="screenshots/notice.png" width="420" alt="Message on the child's PC: not open for you, ask Dad">

You see **which blocked** site or program it was. FamilyTux does not see what else the child visits or writes. The child's window says so, too.

**How it can be bypassed:** the lists help in everyday life, but they are not a vault and do not replace talking to each other.

- A VPN, the Tor Browser or a similar detour leads past the website list. Block such programs or use **New programs only after you allow them**, and leave **Lock down** on in step 4. If FamilyTux notices a VPN or Tor, it tells you. It can miss detours that are disguised or renamed.
- A blocked program often exists as a website, too, such as Discord. Block both then.
- If the child copies or renames a program, FamilyTux does not always recognize it. Games inside Steam can only be blocked together with Steam.
- "Only those on the list" applies to browsers. Other programs, such as games, still reach the internet.
- FamilyTux only knows your list and your keywords. Many bad sites have harmless names, and it does not check what is on an open site.
- A site that hides its name can slip through.
- Phones, tablets, consoles and other PCs are not covered.

For encrypted sites, the browser itself only shows "connection was reset" or something similar. The explanation is in the message at the top of the screen.

### When something stands out

FamilyTux tells you when one of these happens on the child's PC:

- the same blocked site or the same blocked program three times on one day, with a keyword already the first time
- a wrong PIN three times in a row
- a VPN is on, or the child uses Tor
- somebody turns on the emergency off there, the child gets administrator rights, or the service no longer answers

The same thing comes once a day at most. Everything is at the top of the **Rules** tab under **Noticed** until you click **Read**. You can turn it off completely there with **Tell me when something stands out**.

![The top of the Rules tab says what was noticed](screenshots/noticed.png)

**Stay relaxed.** A VPN can be for school, and an ad can lead to a blocked site, too. Ask first. FamilyTux reads no chats, no mails and no keys, and takes no pictures. The child can read what is reported in its window under **What do my parents get to know?**.

## 5. What the child sees

After logging in, a small bright window opens with the time left and answers to the most important questions.

<img src="screenshots/child.png" width="300" alt="The child's window with the time left">

- **15 more minutes, please** sends you a question. You answer yes or no on your PC, FamilyTux has to be open for that.
- A warning appears five minutes and one minute before the end. With a PIN, two more minutes remain to type it.
- When you look at the screen with the eye, an orange sign lights up there at the top right. Explain it to the child once.
- **Call Dad** (or whatever you are called there) rings on your PC. FamilyTux has to be open there.
- **I need help**, **Send a file …** and **Ask for a file …** send you a short message.

### The "I need help" button

Show it to the child once, calmly. It can click a sentence such as "Somebody writes me weird things", write something itself, or just click **Send**.

<img src="screenshots/help.png" width="340" alt="I need help: sentences to click and room for own words">

Only the text is sent, never a picture of the screen. That is on purpose: even a parent must not store or forward pictures that show children sexually.

**When such a message arrives:**

1. Stay calm, go there or call, and thank the child for telling you. No blame and no punishment, or it will say nothing next time.
2. If a stranger wrote to the child, asked for photos or wants to meet: do not answer, do not delete anything, and go to the police. If there is danger, call the emergency number. Write down names, time and program.
3. Many European countries have a free helpline for children at 116 111.

If your FamilyTux is closed, the message waits until you open it. **The button is not meant for an emergency**, the telephone is faster then.

## 6. Helping and calling

Click the PC in the overview. On the left there are three buttons for this:

- **Eye:** you see the screen of the other PC. If nobody is logged in there, just leave the window open: it starts by itself as soon as somebody logs in. If you click **Control** at the top of the window, you also move the mouse and type there. The other PC then always says that it is being controlled. **View only** gives mouse and keyboard back.
- **Telephone receiver:** the call fills the whole screen of the other PC. The camera and microphone there only ever turn on when somebody clicks **Accept**. The red receiver hangs up, and then both are off again.
- **Terminal:** the window looks like the terminal of your own PC, but everything in it happens on the **other** one. The first line says so, too. `exit` takes you back. You do not need it for everyday use.

![You are controlling the other PC. The bar at the top is orange then](screenshots/view.png)

**Can it be declined there?** That depends on the age you chose:

| | Control | Call |
|---|---|---|
| Under 12 | starts at once | opens at once, you can be seen and heard |
| 12 to 17 | asks, a no works twice a day, after that it starts anyway | rings, a no works twice a day, after that it opens at once |
| 18 and older | asks, and a no counts | rings, and a no counts |

If nobody reacts at 12 to 17, it starts after 30 seconds. A no only counts for that day, and once you were able to control or call, counting starts over. Other accounts on the child's PC are always asked like adults. You can change the tier in the **Rules** tab or in the window with the screen (the button with the people).

**Sending and getting files and folders:** drag a file or a whole folder from your PC into the window with the screen and drop it. Or click the button with the sheet at the top, and the small arrow next to it for folders. Everything is then in the **Downloads** there. The next button gets things from there into your Downloads: a click on a file gets it, the sign on the right of a folder gets the whole folder. The other PC shows a notice each time, and adults are asked first whether you may see their files.

<img src="screenshots/files.png" width="420" alt="Getting something: the folders on the other PC">

**Clipboard:** copy with Ctrl+C on one PC, paste with Ctrl+V on the other. In between, click the button with the clipboard once:

![The clipboard menu: send over or get from there](screenshots/clipboard.png)

- **Send my clipboard over:** copy something on your PC and click this. Over there you paste it with Ctrl+V
- **Get the clipboard from there:** the other way round, you paste what was copied there last

It works with text, links and pictures. If you copied files, they go along and are in the Downloads afterwards. Nothing moves by itself. The other PC shows a notice each time, adults are asked before you get theirs, and FamilyTux does not copy passwords from a password manager.

**Files from the other PC:** it can also start there. **Send a file …** brings you the homework to print, for example, and **Ask for a file …** asks for the photos from the zoo. A bar appears at the bottom of your window. Click **Show**, then **Accept** or **Choose a file …**. The file is then in the Downloads. Only open what you expect. Adults find the buttons when they open FamilyTux there.

![The messages from the other PC are at the bottom of the window](screenshots/mail.png)

**Being called:** adults can call you, too. They open FamilyTux there and click **Call Grandson**, or whatever you are called there.

This is what a call looks like for the child before accepting. It can already see and hear you, but you see and hear nothing from there yet:

![The call on the child's PC with the Accept button](screenshots/called.png)

### Looking up what happened

Click the clock in the toolbar on the left. In the overview it shows the **log** of all PCs, on the page of a PC only that one's. It says who asked for help, a file or more time and when, which files went back and forth, who called and what stood out. On the right you see what became of it.

<img src="screenshots/log.png" width="460" alt="The log with a call for help, files and requests, sorted by day">

The button at the top left saves it as a table that LibreOffice opens, for example. Only the entries are kept, never the files themselves. It is only on your PC, and entries are dropped by themselves after a year. The trash can next to it clears it.

## 7. Updates and cleaning up

In the **Updates** tab you search for and install updates for the other PC, and clean it up. You do not have to wait until one is done: just click the next one. **Then** and what is coming shows at the top, and it starts by itself. **Never mind** takes it back.

## 8. Backing up pictures and documents

If a PC breaks or somebody deletes something by mistake, you get it back from a backup. Tell adults beforehand that you back up their folders, because you can open the files afterwards.

**Prepare once:**

1. Click **Backups** in the toolbar on the left, then **Add destination …**. The easiest is a folder on an external drive. For OneDrive or Google Drive you need one more small program: `sudo dnf install rclone`
2. Choose a **Backup password** there with at least ten characters. **Write it down on paper and keep it safe.** Without it nobody gets the files back, not even you

**Back up:**

1. Open the other PC in FamilyTux and click the **Backup** tab. Under **Destination**, choose where backups go
2. Under **Personal folders**, click the account. The usual folders such as documents and pictures are already ticked the first time
3. The small arrow shows what is inside a folder, so you can leave out single ones. A dash instead of a tick means: only part of it. Click **Use**
4. Click **Back up now** and leave FamilyTux open until the bottom of the window says it is done

<img src="screenshots/folders.png" width="380" alt="Lena's folders with ticks, the Screenshots folder is left out">

FamilyTux only backs up when you click. Best do it regularly, for example every first Sunday of the month. Saved games are often in hidden folders, which the switch at the bottom of the window shows. **Advanced** is meant for servers, you do not need it at home.

**Getting something back:** in the same tab, click **Restore …** under **Existing backups**. FamilyTux checks the archive and then asks how:

<img src="screenshots/restore.png" width="300" alt="Restore: only what is missing, into a new folder or to the original location">

- **Only bring back what is missing:** almost always the right one. Deleted files come back, everything else stays as it is
- **Into a new folder:** for a look, only an administrator can open it
- **To the original location:** careful, this replaces newer versions with the old ones from the backup

If the backup is somewhere else, click **Another backup …** at the top right. There you choose a file on your PC or one of your places, such as OneDrive, and see all backups in it, including those of other PCs.

## 9. Taking FamilyTux to a new PC

If **your** PC breaks, FamilyTux is gone, too, and you would have to pair every PC again. A backup of FamilyTux itself saves you that.

**Right now, while everything works:**

1. In the overview, click **Back up and move FamilyTux …** in the toolbar on the left. It is the button right below the two for the PC list

   <img src="screenshots/move.png" width="400" alt="The window with Save a backup and Bring back a backup">

2. Click **Save a backup …** and make up a password with at least ten characters. **Write it down on paper.** It may be the same as for your other backups
3. Save the file on a USB stick and keep it safe. The file is tiny

When you add a PC later, do this again. The same window tells you whether you need to.

**On the new PC:**

1. Install FamilyTux as in [step 1](#1-install-familytux-on-your-pc) and open it
2. Click **Bring back from a backup …**, choose the file and enter the password

   ![The empty start page with the button Bring back from a backup](screenshots/empty.png)

3. FamilyTux shows which PCs are in it. Click **Bring back**. It restarts, and all PCs are back

Only use FamilyTux on the new PC afterwards. If two work at the same time, they overwrite each other's rules. If you give the old PC away, erase it completely first, because the key to your PCs is still on it.

It includes PCs, rules, settings, the log and the access to OneDrive or Google Drive. It does not include the backups of the other PCs or the **Backup password**, which you enter once more on the new PC.

> **Whoever has the file and the password gets into all your PCs.** If both have fallen into the wrong hands, unpair the PCs and pair them again.

## 10. Protecting access even better

FamilyTux opens the other PCs with a **key**, a small file on your PC. Both of these are optional and done in a minute.

### On the go

This is how you reach your PCs when you or they are not at home, for example when your child is at a friend's place. There is nothing to set up on the router, and you need no fixed address at home.

In the overview, click **On the go …** in the toolbar on the left, the button with the shield. There you choose the way and can switch at any time:

| | Through my server | Direct |
|---|---|---|
| What you need | a small Linux server on the internet that you log in to over SSH with a key | a free account at a DNS provider |
| Where it works | almost everywhere | mostly between two home connections and on a phone hotspot. Often not in hotels and schools |

**Through my server**

1. At the provider of the server, allow **UDP 51820** for incoming connections. At Oracle, you do that in the web console, in the network under **Security Lists**
2. Choose **Through my server**, enter address and user and click **Set up**. Fedora asks for your password once, FamilyTux does the rest

**Direct**

The internet addresses of your devices change. So each device reports its address under a fixed name to a DNS provider. Which one is up to you.

1. Choose **Direct** and your provider
   - **deSEC** is the easiest: create an account there once and enter email and password. FamilyTux creates the names by itself. The password is not stored, the devices get a token that can only change the addresses of this one domain
   - At the others, you create a name of its own for each device and enter it. The short name is enough, for example `dad`. The ending of your provider is shown above and can be changed if you picked another one there. Add what the provider gives you to copy:

   | Provider | What you paste |
   |---|---|
   | DDNSS.de | the update key or the whole update URL, not the password of the website |
   | dynv6 | the HTTP token or the whole update URL |
   | DuckDNS | the token or the whole update URL |
   | IPv64.net | the finished update URL from the [DynDNS helper](https://ipv64.net/dyndns_helper) or the key in it |
   | spDYN | an update token of its own for each name |
   | STRATO | a domain from your package as the user and your password for DynDNS |
   | Another provider | the update URL, best the one for a FritzBox, and user and password if needed |

   FamilyTux picks the key and the ending out of a whole update URL. IONOS does not work, because its update URL contains no name
2. Click **Set up**. Fedora asks for your password once

If a PC joins later, the same window says so. Then click **Finish**.

**With both ways**, every paired PC joins by itself as soon as your device reaches it in the home network. From then on, FamilyTux uses the home network at home and the tunnel elsewhere. Next to the PC it then says **Away** instead of **LAN**. Best switch the way at home: PCs that are elsewhere join again only once they are back.

**What goes through the tunnel:** only FamilyTux, and only from your device to the PCs. Browsing, games and videos take their normal way everywhere. It is encrypted twice, with WireGuard and SSH inside. Your server sees who sends how much and when, but no contents. The DNS provider only learns the internet addresses of your devices. Anybody who knows the names can look them up, so do not pass them on.

**Not working right now?** Open **On the go …** and click **Check now**. It says for every device whether it answers and what the reason may be. The other PC has to be on and online. If a network does not allow the tunnel, another network helps, or the way through your server. After a change of network, the direct way takes up to three minutes, after a new address from the internet provider sometimes five. Until then, the overview and the window say which attempt is running. If it does not work at all, **Log** in the same window copies what happened in every attempt, without addresses and keys.

**What about a phone hotspot?** Many mobile networks change the port number that a device arrives with on the internet. FamilyTux copes with that in most cases:

1. If both sides have IPv6, it uses that
2. Otherwise the device asks which port number it arrives with and tells the other side through your DNS provider
3. If that is not enough, or the number is different for every destination, both devices briefly try many port numbers until two of them meet. For just under 20 seconds, many small packets go out. This can take a few minutes

It is not possible if both devices are in such a network and one of them has no IPv6, or if a network blocks the tunnel completely. The window says so then.

For step 2, FamilyTux asks Cloudflare and Google (STUN), only with the direct way and only while there is no connection. They only see your internet address. At the DNS provider, the port number is in the field for IPv6, as an address that starts with `100::`. So steps 2 and 3 need a provider that knows IPv6. They do not work with spDYN.

**Turning it off:** choose **Off**, then **Remove the tunnel everywhere**. Do that before you remove FamilyTux from your PC, too. Names that you created at a provider yourself are deleted there.

### A passphrase for your key

A passphrase is an extra password. If somebody copies the file, it is of no use to them without it.

1. In the overview, click **Protect the key …** in the toolbar on the left, the button with the key

   <img src="screenshots/key.png" width="400" alt="The window Protect the key with passphrase, repeat and the switch for the keyring">

2. Make one up. Six characters are enough, but we recommend three or four random words in a row. That is easy to remember and hard to guess. A short one is quickly found by trying if somebody has copied the file. **Write it down on paper.**
3. Leave **Remember in the keyring** on, then FamilyTux does not ask every time it starts. The keyring is where your Fedora keeps passwords, and it opens when you log in

The same button lets you change it later or take it away again. If you have a backup of FamilyTux from [step 9](#9-taking-familytux-to-a-new-pc), save it again afterwards.

The passphrase protects from now on. If you think somebody copied the file before that, unpair the PCs and pair them again.

**Forgot the passphrase?** Then a backup of FamilyTux from before helps. Without one, you pair all PCs again.

### On the other PC: SSH with a key only

SSH is the way FamilyTux gets into the other PC. Fedora also accepts passwords there. So whoever is on the same network and guesses one would get in. This is how you turn that off:

1. Open the other PC in FamilyTux and scroll all the way down in the **Overview**
2. Turn on **SSH with a key only**

![The switch SSH with a key only in the overview of a PC](screenshots/ssh.png)

Whoever sits at the PC does not notice anything and logs in as always. FamilyTux checks before and after that it can still get in itself. If not, everything stays as it was. Unpairing takes the setting back.

Do you sometimes log in to this PC yourself in a terminal, with `ssh` and a password? That no longer works afterwards, you need a key of your own there then.

## If something goes wrong

| What you see | What helps |
|---|---|
| The other PC is not found | Are both on the same network, with FamilyTux open on both? A guest Wi-Fi keeps devices apart. |
| The child has no time limit | Is it logged in with **its own** account? No rule applies to an account with administrator rights. |
| Something new is missing on the other PC after updating FamilyTux | Leave FamilyTux open on your PC for a few minutes while the other one is on. It updates it by itself, there is nothing to do there. |
| No picture when viewing the screen | Somebody has to be logged in on the other PC. GNOME does not share the login screen or the lock screen. Leave the window open, then it starts by itself afterwards. Updates, restart and screen time work anyway. If the window shows a message, send it as an [issue](https://github.com/mordu646/familytux/issues). |
| No picture or sound in a call | Does the PC have a camera and a microphone that work in other programs, too? For some MacBooks, Linux lacks the driver. The call works anyway, just without the missing part. |
| Letters such as ü are missing while controlling | The other PC is set to a keyboard that does not have them. Choose yours there under Settings, Keyboard. |
| A site does not open for the child although it should | **Rules** tab, **Websites**: if it is listed under **Recently blocked**, click **Allow**. Then reload the page there. |
| A site still opens although it is blocked | Was it already open? Close the browser there completely once. If the **Rules** tab shows a problem at the top, send it as an [issue](https://github.com/mordu646/familytux/issues). |
| **Personal folders** shows no account or "not loaded" | Is the other PC on? If it was added without pairing, FamilyTux lacks the right to read there. How to give it is in the help (F1) under “Permissions on the PCs”. |
| Pasting on the other PC brings something old | The clipboard only goes over at the press of a button. In the window with the screen, click the clipboard and then **Send my clipboard over**. |
| A PC is unreachable after the move | Both have to be on the same network. PCs you added without pairing still need your own SSH key on the new PC. |
| “The key to your PCs is still locked” | Open the PC, click **Unlock …** at the top and enter your passphrase. |
| A message from the other PC does not arrive | Is FamilyTux open on your PC, and is the other PC on? Then it takes a minute at most. It does not work for PCs added without pairing. |
| You cannot get at anything any more | The app menu on the child's PC has the emergency off of **Hearthguard**. With an administrator's password it lifts all locks. |

## Limits by target system

FamilyTux is young. This is an honest list of what has been tried where, as of 0.23.9:

| System of the other PC | How it was checked | What |
|---|---|---|
| Fedora Workstation 45 with GNOME | **on real devices** | pairing, unpairing, updates, queued actions, screen time, viewing, control, video calls, backing up to a folder, OneDrive and Google Drive, restoring from a folder, telling you when something stands out, keywords, the help button, messages and files from the other PC, the log, sending and getting files and folders, the clipboard, waiting for somebody to log in, backing up FamilyTux and bringing it back, the passphrase for the key, SSH with a key only, on the go with the direct way over a phone hotspot, with viewing, control and video calls (one mobile network, DNS provider DDNSS.de) |
| Fedora Workstation 45 with GNOME | only in a test environment | on the go through your own server, the direct way with other DNS providers, lists for websites (checked with Firefox) and programs, names of your own on the call button, moving to a PC that is really a different one |
| Ubuntu 26.04 | only in a test environment without a screen | load, updates, installing, removing and cleaning up |
| Debian, other Ubuntu versions, other Fedora versions | **untested** | updates and software are meant to work there |
| Desktops other than GNOME, such as KDE | **untested** | viewing and control do not work there, they need GNOME |
| Silverblue and other atomic systems | **untested** | only displayed, not maintained |

The invitation file, the small program on the other PC and video calls need Fedora there.

These limits are known:

- **Login screen and lock screen:** neither the eye nor the clipboard works there. GNOME does not share these on purpose.
- **Orange sign:** a click on it always ends viewing and control, even under 12. GNOME wants it that way, but you can start again right away.
- **Different keyboard:** while controlling, characters are missing that the other PC's keyboard does not have, such as ü on an English one.
- **Block lists:** they can be bypassed, see [step 4](#blocking-websites-and-programs). For websites the other PC needs `nftables`, which Fedora Workstation includes.
- **Camera:** for some older MacBooks, Linux comes without a camera driver. The call then works without a picture from there.

**You have a different system?** Tell us what works and what does not: [report about your system](https://github.com/mordu646/familytux/issues/new?template=system_report.yml). You can also improve something yourself and send a [pull request](https://github.com/mordu646/familytux/pulls). Please do **not write passwords, PINs, private addresses or names** there, because everybody can read it.

## Getting rid of it

1. On your PC, open the page of the other PC, click the trash can on the left (or **Unpair this PC completely …** at the bottom of the **Rules** tab), then **Unpair**. The other PC has to be on. FamilyTux removes everything it brought there: screen time with all its locks, its program, its account and its key. If remote access (SSH) was off before, it is off again.
2. At the end you see what was removed and what stayed. The child's account and files stay, unless you tick the box to delete them before unpairing. That cannot be undone.

   <img src="screenshots/unpair.png" width="340" alt="The list after unpairing: removed and kept">

3. To get rid of FamilyTux completely, then on your PC: `sudo dnf remove familytux`

**Only for emergencies**, when your PC is gone or unpairing does not work: these commands clean up the **other** PC by hand. If one says that something does not exist, that is fine. Leave out the last line if you use SSH there yourself.

```bash
sudo hearthguard-agent uninstall
sudo dnf remove familytux familytux-client
sudo rm -f /etc/sudoers.d/familytux-konto
sudo rm -rf /etc/familytux
sudo rm -f /etc/ssh/sshd_config.d/00-familytux.conf
sudo systemctl try-reload-or-restart sshd
sudo sed -i '/^# FamilyTux Anfang/,/^# FamilyTux Ende/d' /etc/pam.d/sshd
sudo userdel -f -r familytux
sudo systemctl disable --now sshd
```
