#!/usr/bin/env python3
"""
Harmonize keywords in a BibDesk .bib file.

Reads library-bibdesk.bib, maps ~964 heterogeneous keywords to ~38 canonical
keywords, removes noise (copyright fragments, broken LaTeX, generic terms),
and writes the result to library-bibdesk-harmonized.bib.
"""

import re
import sys
from collections import defaultdict
from pathlib import Path

BIB_INPUT = Path.home() / "Documents" / "library-bibdesk.bib"
BIB_OUTPUT = Path.home() / "Documents" / "library-bibdesk-harmonized.bib"

# ── Canonical keyword groups ──
# Each key is the canonical keyword; values are all original strings that map to it.
GROUPS = {
    "quality of experience": [
        "quality of experience", "QoE", "Quality of Experience", "qoe",
        "Quality of experience", "QoE (Quality of Experience)",
        "Quality of Experience (QoE)", "quality of experience (QoE)",
        "Phrases: Quality of experience", "quality of experience.",
        "of experience", "quality of experience {\\'a}",
        "quality", "Quality",
        "Quality of experience (QoE)", "Video Quality of Experience (QoE)",
        "Quality of experience assessment",
        "quality of life", "quality of sensory experience",
    ],
    "video quality": [
        "video quality", "Video quality", "Video Quality",
        "video quality assessment", "Video quality assessment",
        "Video Quality Assessment", "subjective video quality assessment",
        "Subjective video quality assessment", "video quality metrics",
        "video quality model", "Video quality model",
        "video quality estimation", "perceptual video quality",
        "perceptual quality", "perceptual quality model",
        "audiovisual quality", "Audiovisual quality",
        "multimedia quality", "objective quality metric",
        "signal-driven model",
        # merged: image quality
        "image quality", "Temporal pooling",
        "temporal pooling", "temporal pooling methods",
    ],
    "video streaming": [
        "video streaming", "Video streaming", "Video Streaming",
        "Streaming media", "streaming media", "streaming", "Streaming",
        "internet video", "Internet video",
        "streaming video", "video services",
        "video Web sites", "Online video services", "ott applications",
        # merged: live streaming
        "live streaming", "Live Video streaming",
        "live video", "mobile live streaming",
        # merged: video on demand
        "Video on demand", "Video-on-Demand (VoD)",
        "VoD service", "video popularity", "view source",
        # merged: broadcasting
        "Broadcasting", "broadcast quality level",
        "digital video broadcasting", "television broadcast",
        "TV", "high definition television",
        "broadcasting system", "transmission channel",
        "uncompressed transmission",
        # merged: multimedia
        "multimedia", "Multimedia communication",
        "multimedia communication", "multimedia streaming",
        # merged: Netflix
        "Netflix", "netflix",
        # merged: sports video
        "Sports", "sport",
        "adaptive sports content streaming",
        "camera switching", "Cameras", "Tablet",
    ],
    "adaptive streaming": [
        "HTTP adaptive streaming", "http adaptive streaming",
        "HTTP Adaptive Streaming", "HTTP adaptive streaming services",
        "HAS", "HAS services",
        "Adaptive video streaming", "adaptive video streaming",
        "adaptive streaming", "Adaptive streaming",
        "DASH", "dash",
        "dynamic adaptive streaming over HTTP",
        "dynamic adaptive streaming over http",
        "dynamic adaptive streaming over",
        "MPEG-DASH", "mpeg-dash",
        "Adaptive Bitrate Streaming", "Adaptive bitrate streaming",
        "adaptive bitrate streaming", "Adaptive Bitrate (ABR) Streaming",
        "ABR", "ABR schemes",
        "HTTP Adaptive Streaming (HAS)",
        "adaptive multimedia streaming",
        "HTTP adaptive video streaming",
        "HTTP Video", "http video streaming",
        "adative streaming", "HTTP streaming", "http streaming",
        "HTTP Streaming", "HTTP", "http",
        "Adaptive", "Adaptive systems",
        "dynamic streaming",
        "Adaptation logic benchmarking",
        "Adaptation models", "Adaptation",
        "adaptation techniques",
        "Adaptive bitrate video streaming",
    ],
    "subjective testing": [
        "subjective testing", "subjective test", "Subjective testing",
        "Subjective tests", "subjective tests",
        "subjective quality assessment", "Subjective quality assessment",
        "Subjective Quality Assessment",
        "subjective evaluation", "Subjective evaluation techniques",
        "subjective assessment", "Subjective study",
        "subjective experiment",
        "subjective video quality experiment",
        "Subjective field study",
        "quality of experience experiments",
        "subjective qual-",
        "Subjective quality evaluation",
        "subjective quality of experience",
        "Subjective quality of experience",
        "quality assessment", "Quality assessment", "quality assessment tool",
        "subjective", "subjective video quality assessment",
        "Subjective video quality assessment",
        "Subjective and objective quality",
        "Evaluation/methodology", "evaluation",
        "testing",
        "Video subjective quality", "laboratory studies",
        "quality ratings", "subjective QOE data validity",
        "Lab and Field Trials",
        "environment effect", "language effect",
    ],
    "network measurement": [
        "Network measurements", "network measurements",
        "Network measurement", "Measurement", "measurement",
        "measurement techniques", "measurements",
        "internet measurement", "Mobile Network Measurements",
        "monitoring", "Network monitoring",
        "Quality monitoring", "Passive monitoring",
        "Crowd-sourced Measurements", "measurement-tools",
        "Real-time Traffic Monitoring",
        # merged: DNS, SDN, encrypted traffic, peer-to-peer
        "DNS",
        "Software defined networking",
        "Network function virtualization",
        "Service defined networks",
        "Encryption", "Service monitoring",
        "encrypted traffic", "in-network QoE estimation",
        "peer-to-peer", "Peer-to-Peer", "data recovery",
    ],
    "video coding": [
        "video coding", "Video coding", "Video compression",
        "video compression", "compression",
        "Coding efficiency", "coding efficiency", "coding",
        "Encoding", "video encoding", "Video transcoding",
        "encoding ladder", "video signal processing",
        "encoder", "video codec",
        "scalable video adaptation", "scalable video coding (SVC)",
        # merged: VP9/WebM, MPEG-2
        "vp9", "webm",
        "MPEG-2", "mpeg2", "MPEG2",
    ],
    "user behavior": [
        "user behavior", "User behavior", "User Behavior",
        "behaviour", "behavior",
        "behavioral analysis", "Behavioral analysis", "behavioral",
        "behavioral data", "viewing behavior",
        "user-viewing activities", "post-adoptive behavior",
        "human behavior", "interactive viewing",
        "user activity", "user-generated content",
        "user behavior based QoE evaluation method",
        # merged: behavior change, second screen
        "behavior change", "behavior theory",
        "conservation education", "education and woods institute",
        "for the environment", "palo alto", "stanford university",
        "second screen interaction",
        "interactive storytelling", "transmedia storytelling",
    ],
    "quality of service": [
        "quality of service", "Quality of service",
        "Quality of Service", "QoS", "qos",
        "Quality of service (QoS)", "-QoS",
        "Service Level Agreement", "Service level agreements",
        "telecommunication services",
        "Service management", "Telecom services",
    ],
    "perception": [
        "perception", "Perception",
        "human perception", "visual perception",
        "audiovisual perception",
        "Perception theory", "Phenomenal realness",
        "Phenomenological observations",
        "Psychophysics", "human visual system",
        "Human visual system (HVS)",
        "cognition", "attention",
        "human factors",
        "perceptual video compression",
        "quality perception",
        "age-related differences", "background knowledge",
        "complicated electronic devices", "middle-aged adults",
        # merged: labeling effect, social psychology
        "Labeling effect", "labeling effect",
        "Discrimination", "Immigration", "Migrant",
        "Minimal group", "Prejudice", "Processing fluency",
        "culture",
        "big-5", "enjoyment", "hofstede", "personality",
        "social computing", "social networks",
    ],
    "statistics": [
        "correlation", "statistical significance",
        "parametric versus nonparametric test",
        "P-value", "Significance testing",
        "Error control", "Evidence", "Likelihood",
        "Subjectivity", "reliability", "scales",
        "methodology", "psychometrics",
        "statistical analysis",
        "mathematical analysis", "mathematical modeling",
        "double stimulus continuous quality", "dscqs",
        "single stimulus continuous quality", "sscqe",
        "DSIS", "ACR", "ACR-HR",
        "absolute category rating with hidden reference",
        "double stimulus comparison scale", "dscs",
        "comparison",
        "subject screening", "inter experiment",
        "quality ruler", "single stimulus",
        "Pair Comparison", "Preference",
        "Rating Times", "rating times",
        "self-reported confidence",
        "demand characteristics", "good-subject effect",
        "awareness of the study", "previous knowledge",
        "Causal inference", "quasi-experimental design",
        "censored poisson regression", "mixture model",
        "empirical study", "survey", "system usage",
    ],
    "user experience": [
        "User experience", "User experience evaluation",
        "Long-term user experience",
        "Hedonic Quality", "UX Concept", "Holistic Definition",
        "Hassenzahl", "Term User Experience",
        "User satisfaction", "user satisfaction",
        "Customer experience", "Consumer experience",
        "Customer opinion",
        "measurement of user satisfaction",
        "user subjective experience",
        "Aesthetics", "Loading time",
        "Quality of information", "Usability",
        "Web browsing", "Web QoE",
        "Acceptability", "Recommendation",
        "active help systems", "adaptive and adaptable systems",
        "collaborative human", "critiquing systems",
        "design environments", "high functionality applications",
        "human computer interaction", "human computer inter action",
        "user modeling",
        # merged: technology acceptance, flow experience
        "technology acceptance",
        "Technology acceptance model (TAM)",
        "IT adoption", "IT use", "IT value",
        "cognitive dissonance",
        "multi-access device",
        "technology trends",
        "Cognitive concentration", "Flow experience",
        "Media content",
        "The digital multimedia broadcasting (DMB)",
    ],
    "machine learning": [
        "Machine Learning", "Machine learning", "machine learning",
        "reinforcement learning",
        "Ensemble method", "ensemble method",
        "Feature engineering", "feature engineering",
        "Convolutional neural network (CNN)",
        "Random neural network",
        "Predictive models", "Multitask Learning",
        "Bayesian networks",
        "Recommendation and Ranking", "Selection Bias",
        "pattern mining", "Time series pattern mining", "time series",
        "dynamic optimizer",
        # merged: data mining
        "data mining", "Data mining",
        "Web mining", "Web session clustering",
        "Web session similarity measurement",
        "pattern clustering", "algorithm",
        "chronologically ordered page access sequences",
        "click-stream visitation",
        "sequence alignment", "sequences",
        "Clustering algorithms", "Filtering algorithms",
        "Information filtering", "Information filters",
        "Partitioning algorithms", "Pattern analysis",
        "Web server", "Electronic learning",
        "data-driven analysis",
    ],
    "bitrate adaptation": [
        "bitrate adaptation", "Bitrate adaptation",
        "Rate Adaptation", "rate control",
        "Rate-distortion", "rate model",
        "Bit rate", "Bit rate estimation",
        "bitrate adaptation strategies",
        "adaptive signal processing",
        "Gittins policy", "Index rule",
        "Markov Decision Process",
        "bitrate distribution", "bitrate switching frequency",
        "startup bitrate level", "variable bitrates",
        "fixed-rate streaming",
    ],
    "mobile video": [
        "mobile video", "Mobile video", "Mobile Video",
        "mobile video quality", "Mobile video quality",
        "mobile video service", "mobile video services",
        "mobile vod", "mobile", "Mobile",
        "Mobile TV", "mobile tv",
        "OTT mobile streaming video", "over-the-top mobile streaming video",
        "HTTP mobile streaming",
        "mobile computing", "Mobile computing",
        "mobile video database",
    ],
    "QoE modeling": [
        "QoE modeling", "QoE model", "QoE Models",
        "quality model", "Quality model",
        "QoE optimization", "Quality of Experience optimization",
        "QoE inference", "objective quality model",
        "SOS hypothesis", "diversity of user ratings",
        "QoE representation",
        "QoE evaluation",
        "QoE performance",
        "QoE factors",
        "end-to-end QoE evaluation",
        "Cumulative quality",
        "video QoE", "modeling",
    ],
    "YouTube": [
        "YouTube", "youtube",
    ],
    "mean opinion score": [
        "MOS", "Mean Opinion Scores (MOS)",
        "mean opinion score {\\'a}",
        "MOS values", "Subjective MOS", "Objective MOS",
        "rating",
        "Mean opinion scores",
    ],
    "mobile networks": [
        "mobile networks", "Mobile networks",
        "Mobile communication", "mobile communication",
        "mobile network technology",
        "3GPP LTE networks", "LTE", "3GPP",
        "3G mobile communication", "GBR",
        "scheduling", "resource allocation",
        "Wireless communication", "wireless networks",
        "network layer",
        "user-centric mobile network management",
        "user-centric mobile network planning",
        "heterogeneous access networks",
        "3G/HSPA Networks",
    ],
    "virtual reality": [
        "virtual reality", "Virtual reality",
        "360$\\", "^{\\circ}$ video",
        "omnidirectional video", "Omnidirectional video",
        "omnidirectional content",
        "VR/360$\\",
        "^{\\circ}$ videos|Omnidirectional Videos|Context|Simu",
        "360-degree video",
        "Immersive communication",
        "265 tiles", "im-", "mersive media", "tiled streaming",
        # merged: simulator sickness
        "simulator sickness", "Simulator sickness",
    ],
    "HEVC": [
        "HEVC", "hevc", "high efficiency video coding",
        "high efficiency video coding (HEVC)", "HEVC coding",
        "-video coding", "h.265",
    ],
    "TCP/transport": [
        "TCP", "transport protocols", "Throughput",
        "bandwidth", "Bandwidth", "traffic",
        "Network traffic modeling",
    ],
    "encoding optimization": [
        "CRF prediction", "Per-title encoding",
        "two-pass encoding", "constant quality",
        "quantization parameter", "parallel encoding",
        "multipass rate control", "optimization", "Optimization",
        "histogram",
        "just noticeable difference", "Just noticeable difference (JND)",
        "Codec configuration",
    ],
    "stalling": [
        "stalling", "Stalling",
        "stalling events", "video stalling",
        "rebuffering", "startup delays",
        "variable video quality", "quality fluctuation",
        "time-varying quality",
    ],
    "3D video": [
        "3D video", "multiview video", "mvc",
        "stereoscopic 3D", "Stereoscopic 3D", "stereoscopic 3d",
        "stereoscopic video", "3D video quality",
        "Three-dimensional displays", "stereo image processing",
        "visual comfort", "visual discomfort",
        "3D multimedia services", "3DTV",
        "monoscopic video", "Content selection", "content selection",
        "Scene selection", "scene",
        "transmission errors",
    ],
    "UHD": [
        "UHD", "uhd", "UHD/4K", "Ultra HD",
        "Ultra-high definition",
        "4K-ultra-high definition (UHD)",
        "UHD resolution", "UHDTV", "Ultra HDTV",
        "ultra high definition television", "Upscaling",
    ],
    "content features": [
        "Content feature", "Content", "content influence",
        "capture quality", "content generation tool", "dataset",
        "video sequences", "Video sequences",
        "image sequences", "video samples",
    ],
    "objective quality metrics": [
        "PSNR", "psnr", "SSIM", "VQM", "vqm",
        "BD-PSNR", "BD-Rate", "Bj{\\o}ntegaard delta",
        "Objective quality assessment", "objective quality assessment",
        "Full-reference model", "Metadata-based model",
        "Objective metrics", "Objective evaluation techniques",
        "objective testing",
        "objective video quality metrics", "Rate-distortion curves",
    ],
    "user engagement": [
        "user engagement", "User engagement", "engagement",
        "quitting ratio", "quitting rate",
        "Quitting", "Quitting ratio",
        "Viewing time", "Viewing Abandonment",
        "sojourn time",
    ],
    "spatial/temporal information": [
        "Spatial Information", "Temporal Information",
        "spatial information", "temporal information",
        "video resolution", "Video resolution",
        "Spatial resolution", "image resolution",
    ],
    "crowdsourcing": [
        "crowdsourcing", "Crowdsourcing", "crowdsourcing study",
    ],
    "H.264/AVC": [
        "AVC", "avc", "H.264", "h.264", "H.264/AVC",
        "advanced video coding", "mpeg-4 part 10 avc",
    ],
    "CDN": [
        "CDN", "content delivery",
        "content distribution networks", "Content distribution networks",
        "cdn-isp collaboration", "network optimization",
        "Internet content delivery",
    ],
    "net neutrality": [
        "Network neutrality", "net neutrality", "Net neutrality",
        "Internet neutrality", "zero-rated",
        "Differentiated charging",
        "Application aware networks",
        "network neutrality",
        "Pricing", "Efficiency",
        "Internet service provider",
        "Meta-frontier function",
        "Internet application",
        "Fairness", "Fairness index", "fairness", "fairness index",
    ],
    "eye tracking": [
        "eye tracking", "Eye-tracking",
        "Visual attention", "focus of attention",
        "saliency", "region of interest",
        "head pose estimation",
    ],
    "binge-watching": [
        "binge-watching", "binge watching", "binge- watching",
        "media marathoning", "opening credits", "end credits",
        "recaps", "paratexts", "streaming platforms", "televisions",
        "streaming services",
    ],
    "VoIP": [
        "VoIP", "voip", "Telephony",
        "video teleconferencing", "conferencing",
        "Conversational quality", "Conversation analysis",
        "Delay", "Interaction rhythm", "Interactivity",
        "interactivity", "transmission delay",
        "IP-based communication", "IP-basierte Kommunikation",
        "Interaktivit{\\\"a}t", "Konversationsanalyse",
        "Konversationsqualit{\\\"a}t",
        "{\\\"U}bertragungsverz{\\\"o}gerung",
    ],
    "standardization": [
        "Standardization", "standardization", "P.1203",
    ],
}

# ── Noise patterns ──
# Keywords matching these are removed entirely.
NOISE_PATTERNS = [
    "permission to make", "all or part of", "or hard copies",
    "is granted without fee", "personal or classroom",
    "provided that copies", "this work for",
    "copies are not made", "without fee provided",
    "classroom use is granted", "or distributed",
    "a project that has", "funding from the european",
    "innovation programme", "marie sklodowska", "horizon 2020",
    "paper is part of", "s horizon",
    "the work in this",
    "index terms", "ccs concepts", "additional key words",
    "accepted for publication", "paper 180214",
    "published online", "acm reference format",
    "general terms human", "performance attributes",
    "c4 [performance",
    "capturing user behavior in",
    "characterizing interactive behavior",
    "evaluating quality of experience for streaming",
    "youtube qoe estimation based",
    "peer-to-peer (p2p) systems are",
    "qoe estimation and prediction",
    "as the results indicate",
    "based on decision theoretic",
    "cost effective nature",
    "it changes with the",
    "properties. in order",
    "self-scaling properties",
    "shows that the estimated",
    "this new improved approach",
    "mixed integer linear programming",
    "video rate adaptation al-gorithm",
    "traced back to", "works of allen", "early history",
    "modeling shell systems", "perrault et al", "cohen and perrault",
    "and elaine rich",
    "user model agents", "user model servers", "user model shells",
    "user modeling is usually", "user models",
    "content addition and content distribution",
    "ease of deployment", "in-service qoe is estimated",
    "rificing efficiency", "s redundant traffic",
    "in order to improve the user",
]

NOISE_EXACT = {
    "or", "and", "h", "G", "p", "e", "g", "1", "264", "265", "1031",
    "1203", "1070", "3g", "4k", "14", "17", "25", "2018", "1978", "1979",
    "allen", "rich", "us", "union", "received",
    "tool systems", "p2p", "computer",
    "bonferroni", "mann", "student t-test", "type-i error", "whitney u-test",
    "G.1031", "G.1070", "G.1071",
    # Generic terms
    "Video recording", "Switches", "Internet", "Performance", "performance",
    "Servers", "video", "Observers", "Databases", "Videos", "Web sites",
    "Video", "Visualization", "scale", "and interger linear programming",
    "Performance evaluation", "Motion pictures", "Delays",
    "distorted video", "model distortion", "video databases",
    "definition", "level of organization", "philosophy of science",
    "systems", "Mood", "model predictive", "mpeg",
    "network operator", "Channel delay", "Channel switching",
    "Student experiments", "User interaction", "Best practices",
    "instrumentation and measurement multimedia systems",
    "NGMN P-SERQU project", "ground truth rating data",
    "hypermedia", "time 10 s to 15 s",
    "applications", "future internet", "Scheduling",
    "Telecommunications", "video distribution",
    "broadband", "fixed-line", "metrics", "platforms",
    "affect", "attachment", "memes", "tumblr",
    "web", "central optimization", "hybrid control",
    "Fault isolation", "Lyapunov Optimization", "Optimal Control",
    "Broadband", "Internet access", "Ofcom",
    "Internet video delivery", "Media", "Supply and demand",
    "key video enhancing solutions", "network adaptation",
    "push-based adaptive streaming techniques",
    "service provisioning metric", "wireless multimedia solutions",
    "Computer programming", "Software",
    "google android", "mobile living lab", "platform",
    "recommended online video content", "user-centric measurement",
    "fixed segment durations", "testbed measurements", "variable segment durations",
    "computer-communication networks", "network",
    "comparative analysis", "end user response",
    "hypertext transfer protocol", "network service providers",
    "FTTx", "Multicast", "VCR", "Zipf",
    "Flow control", "Progressive streaming",
    "Information systems \u2192 Multimedia streaming",
    "Networks \u2192 Network resources allocation",
    "Mobile phone",
    "Data Storage Representation", "Data Structures",
    "Image Processing and Computer Vision",
    "Information Storage and Retrieval",
    "Information Systems Applications (incl.Internet)",
    "Multimedia Information Systems",
    "Web and internet services", "Conferences",
    "Human Factors", "Polynomials", "Static VAr compensators",
    "Time measurement", "ergonomics",
    "computer aided instruction", "electronic commerce",
    "jct-vc", "joint collaborative team on",
    "Distortion", "network impairments",
    "HEVC transmission chain", "High definition video",
    "Image color analysis", "full-HD resolution",
    "spatial up-sampling",
    "color", "vision", "visual",
    "distribution",
    "Internet speed", "digital video",
    "global development", "globalization", "infrastructure",
    "Indexes",
    "adaptive streaming service",
    "artificially spliced video samples",
    "end-to-end service", "end-user subjective perception",
    "qoe assessment methodo-",
    "experimental studies in the",
    "in which participants have",
    "psychological sciences often involve",
    "purpose or hypotheses",
    "researchers are often concerned",
    "s true", "some degree of demand",
    "with the presence of",
    "Fast forward", "Fast reverse", "Latency",
    "Periodic broadcast",
    "agent",
    "mobile performance",
    "cloud",
    "Task Execution",
    "sis", "survival analy-", "wavelet denoising",
    "analysis",
    'Konversationsqualit{\\"a}t',
    'Interaktivit{\\"a}t',
    '{\\"U}bertragungsverz{\\"o}gerung',
    "Context-Awareness", "Decision Theory", "Prototyping",
    "Simulations", "User tests", "decision network", "in-service",
    "Initial delay", "Quality switches",
}

# Manual overrides for entries whose keywords are all noise/truncated.
# citekey -> list of canonical keywords to assign.
MANUAL_OVERRIDES = {
    "Li2016": ["subjective testing", "user behavior"],
    "itu-g1031": ["standardization", "quality of experience"],
    "itu-g1071": ["standardization", "VoIP"],
    "itu-g1070": ["standardization", "video quality"],
    "Gopalakrishnan2010": ["user behavior", "video streaming"],
    "Mongy2007": ["video streaming"],
    "Orsolic2016": ["YouTube", "quality of experience"],
    "Kobsa2001": ["user experience"],
    "Huang": ["adaptive streaming", "bitrate adaptation"],
    "Venkataraman2009": ["quality of experience", "video streaming"],
}


def build_lookup() -> dict[str, str | None]:
    """Build a dict mapping every known original keyword to its canonical form (or None for noise)."""
    lookup: dict[str, str | None] = {}

    # Groups
    for canonical, members in GROUPS.items():
        for m in members:
            lookup[m] = canonical

    # Exact noise
    for kw in NOISE_EXACT:
        lookup[kw] = None

    return lookup


def is_noise(kw: str, lookup: dict[str, str | None]) -> bool:
    """Check if a keyword should be removed."""
    if kw in lookup and lookup[kw] is None:
        return True
    kw_lower = kw.lower().strip()
    if len(kw_lower) <= 1:
        return True
    if re.match(r"^\d+$", kw_lower):
        return True
    if any(frag in kw_lower for frag in NOISE_PATTERNS):
        return True
    return False


def map_keyword(kw: str, lookup: dict[str, str | None]) -> str | None:
    """Map a single keyword to its canonical form, or None to remove it."""
    if kw in lookup:
        return lookup[kw]
    if is_noise(kw, lookup):
        return None
    # Unmapped, non-noise keyword: remove it (it's a long-tail term not worth keeping)
    return None


def extract_keywords_field(lines: list[str], start_idx: int) -> tuple[str, int]:
    """
    Extract the full keywords field value starting from start_idx.
    Returns (field_value_text, end_idx) where end_idx is the last line consumed.
    """
    brace_depth = 0
    value = ""
    i = start_idx
    line = lines[i]
    m = re.match(r"(\s*keywords\s*=\s*\{)", line)
    if not m:
        return "", i
    rest = line[m.end():]
    for ch in rest:
        if ch == "{":
            brace_depth += 1
            value += ch
        elif ch == "}":
            if brace_depth == 0:
                return value, i
            brace_depth -= 1
            value += ch
        else:
            value += ch
    # Multi-line
    i += 1
    while i < len(lines):
        for ch in lines[i]:
            if ch == "{":
                brace_depth += 1
                value += ch
            elif ch == "}":
                if brace_depth == 0:
                    return value, i
                brace_depth -= 1
                value += ch
            else:
                value += ch
        value += "\n"
        i += 1
    return value, i


def parse_keywords(value: str) -> list[str]:
    """Split a keywords field value into individual keywords."""
    kws = []
    for kw in re.split(r"\s*[,;]\s*", value.strip().rstrip(",")):
        kw = kw.strip()
        if kw:
            kws.append(kw)
    return kws


def process_bib(input_path: Path, output_path: Path) -> None:
    lookup = build_lookup()

    with open(input_path) as f:
        lines = f.readlines()

    out: list[str] = []
    i = 0
    current_key = None
    stats = {"entries": 0, "modified": 0, "keywords_before": 0, "keywords_after": 0}

    while i < len(lines):
        line = lines[i]

        # Track current entry
        m = re.match(r"@\w+\{(.+),\s*$", line.strip())
        if m:
            current_key = m.group(1)
            stats["entries"] += 1

        # Check for keywords field
        if re.match(r"\s*keywords\s*=\s*\{", line):
            value, end_idx = extract_keywords_field(lines, i)
            original_kws = parse_keywords(value)
            stats["keywords_before"] += len(original_kws)

            # Check for manual override
            if current_key in MANUAL_OVERRIDES:
                new_kws = MANUAL_OVERRIDES[current_key]
            else:
                # Map keywords
                mapped = set()
                for kw in original_kws:
                    canonical = map_keyword(kw, lookup)
                    if canonical:
                        mapped.add(canonical)
                new_kws = sorted(mapped)

            stats["keywords_after"] += len(new_kws)
            if set(new_kws) != set(original_kws):
                stats["modified"] += 1

            # Determine indentation from original line
            indent = re.match(r"(\s*)", line).group(1)

            if new_kws:
                new_line = f"{indent}keywords = {{{', '.join(new_kws)}}}"
                # Preserve trailing comma if original had one
                # Check what comes after the closing brace on the last consumed line
                last_line = lines[end_idx] if end_idx < len(lines) else ""
                close_pos = last_line.rfind("}")
                after_close = last_line[close_pos + 1:].strip() if close_pos >= 0 else ""
                if after_close.startswith(","):
                    new_line += ","
                out.append(new_line + "\n")
            else:
                # No keywords left — remove the field entirely.
                # Also remove a trailing comma on the previous line if it exists,
                # or handle the comma after this field.
                # Skip output for this field.
                pass

            i = end_idx + 1
            continue

        out.append(line)
        i += 1

    with open(output_path, "w") as f:
        f.writelines(out)

    print(f"Entries processed: {stats['entries']}")
    print(f"Entries with keyword changes: {stats['modified']}")
    print(f"Total keyword assignments: {stats['keywords_before']} -> {stats['keywords_after']}")
    print(f"Written to: {output_path}")


if __name__ == "__main__":
    process_bib(BIB_INPUT, BIB_OUTPUT)
