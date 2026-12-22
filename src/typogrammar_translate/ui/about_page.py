"""About screen."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QTextBrowser, QVBoxLayout, QWidget

from .. import APP_NAME, APP_SUBTITLE, REPO_URL, WEBSITE, __version__
from ..resources import resource_path

ABOUT_HTML = f"""
<h3>Open source</h3>
<p>TypoGrammar Translate is free, open-source software released under the
<b>MIT License</b>.
Source code: <a href="{REPO_URL}">{REPO_URL}</a></p>

<h3>Privacy</h3>
<p>Translation and speech run entirely on your computer. Text you translate is never sent
to any server. There is no telemetry, analytics, advertising, crash-report upload or user
account. Network access is used only to download language models you choose and, if you
enable it, to check GitHub for a newer version of the app.</p>

<h3>Third-party software</h3>
<ul>
<li><b>Argos Translate</b> (MIT) &mdash; model package format, package index and BPE
tokenizer. &copy; Argos Open Technologies, LLC.</li>
<li><b>CTranslate2</b> (MIT) &mdash; neural machine translation inference. &copy; SYSTRAN and The OpenNMT Authors.</li>
<li><b>SentencePiece</b> (Apache-2.0) &mdash; subword tokenization. &copy; Google LLC.</li>
<li><b>SacreMoses</b> (MIT) &mdash; tokenization for BPE models.</li>
<li><b>Qt 6 / PySide6</b> (LGPL-3.0) &mdash; user interface. &copy; The Qt Company Ltd.
Qt libraries are dynamically linked and can be replaced by the user.</li>
<li><b>pywin32</b> (PSF-2.0) &mdash; access to the Windows Speech API.</li>
<li><b>NumPy</b> (BSD-3-Clause), <b>PyYAML</b> (MIT), <b>regex</b> (Apache-2.0),
<b>click</b> (BSD-3-Clause), <b>joblib</b> (BSD-3-Clause), <b>tqdm</b> (MPL-2.0 / MIT),
<b>Python</b> (PSF-2.0).</li>
</ul>
<p>Full license texts are included in <i>THIRD_PARTY_NOTICES.md</i> and the
<i>licenses</i> folder of the installation and the source repository.</p>

<h3>Translation models</h3>
<p>Language models are downloaded separately from the Argos Translate package repository
(argos-net.com) and are not part of this application. Licenses differ between models:
the version&nbsp;1.9 models for French, Spanish&rarr;English, Portuguese, Indonesian and Chinese are derived
from OPUS-MT and licensed <b>CC BY 4.0</b> (Tiedemann &amp; Thottingal, &ldquo;OPUS-MT &mdash;
Building open translation services for the World&rdquo;, EAMT 2020). The other models were trained
by Argos Open Technologies on OPUS corpora; their packages do not state an explicit license.
Each installed model folder contains its own README with credits. Several packages also
include Stanza data (Apache-2.0), which this app does not use.</p>

<h3>Trademarks</h3>
<p>TypoGrammar and the tg. logo are trademarks of TypoGrammar and are not covered by the
software license. Windows is a trademark of Microsoft Corporation.</p>
"""


class AboutPage(QWidget):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        logo = QLabel()
        pm = QPixmap(str(resource_path("icons/app_icon_256.png")))
        logo.setPixmap(pm.scaled(112, 112, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        logo.setAccessibleName("TypoGrammar logo")

        name = QLabel(APP_NAME)
        name.setObjectName("PageTitle")
        version = QLabel(f"Version {__version__}")
        version.setObjectName("SectionTitle")
        subtitle = QLabel(APP_SUBTITLE)
        dev = QLabel("Developed by TypoGrammar")
        site = QLabel(f'Website: <a href="{WEBSITE}">{WEBSITE}</a>')
        site.setOpenExternalLinks(True)
        repo = QLabel(f'GitHub: <a href="{REPO_URL}">{REPO_URL}</a>')
        repo.setOpenExternalLinks(True)
        for w in (site, repo):
            w.setTextInteractionFlags(Qt.TextBrowserInteraction)

        info = QVBoxLayout()
        info.setSpacing(4)
        for w in (name, version, subtitle, dev, site, repo):
            info.addWidget(w)

        head = QHBoxLayout()
        head.setSpacing(22)
        head.addWidget(logo, 0, Qt.AlignTop)
        head.addLayout(info, 1)

        body = QTextBrowser()
        body.setOpenExternalLinks(True)
        body.setHtml(ABOUT_HTML)
        body.setAccessibleName("About, licenses and acknowledgements")

        card = QFrame()
        card.setObjectName("Card")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(24, 20, 24, 20)
        cl.setSpacing(16)
        cl.addLayout(head)
        cl.addWidget(body, 1)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 0, 16, 14)
        outer.addWidget(card)
