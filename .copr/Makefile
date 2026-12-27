# COPR baut hiermit direkt aus dem Repo (Quelle "SCM", Methode "make srpm").
spec ?= familytux.spec
version = $(shell sed -n "s/^Version: *//p" familytux.spec)

srpm:
	command -v git >/dev/null && command -v rpmbuild >/dev/null || dnf -y install git-core rpm-build
	mkdir -p "$(outdir)"
	git -c safe.directory="*" archive --prefix=familytux-$(version)/ -o "$(outdir)/familytux-$(version).tar.gz" HEAD
	rpmbuild -bs --define "_sourcedir $(outdir)" --define "_srcrpmdir $(outdir)" "$(spec)"
