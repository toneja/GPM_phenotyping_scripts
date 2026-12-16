#!/bin/sh

# verify pip is installed
which pip3
if [ $? != 0 ]
then
	echo "pip3 missing..."
	exit 1
fi

# install python packages
PKGS="matplotlib \
numpy \
openpyxl \
pandas \
pillow \
requests \
scikit-learn \
scipy \
statsmodels \
tabulate"
for P in $PKGS
do
	pip3 install "$P"
	if [ $? != 0 ]
	then
		echo "Unable to install $P..."
		exit 1
	fi
done

# Install standalone ImageJ
ARCH=$(uname -m)

if [ "$ARCH" = "arm64" ]; then
    URL="https://wsr.imagej.net/distros/osx/ij154-osx-arm-java13.zip"
elif [ "$ARCH" = "x86_64" ]; then
    URL="https://wsr.imagej.net/distros/osx/ij154-osx-java8.zip"
else
    echo "Unsupported Mac architecture: $ARCH"
    exit 1
fi

TMP_DIR=$(mktemp -d)
trap 'rm -rf "$TMP_DIR"' EXIT

echo "Downloading ImageJ..."
curl -fL "$URL" -o "$TMP_DIR/imagej.zip" || exit 1

echo "Extracting ImageJ..."
unzip -q "$TMP_DIR/imagej.zip" -d "$TMP_DIR"

APP_SOURCE=$(find "$TMP_DIR" -maxdepth 3 -name "ImageJ.app" -type d -print -quit)

if [ -z "$APP_SOURCE" ]; then
    echo "Unable to locate ImageJ.app in downloaded archive."
    exit 1
fi

mkdir -p "$HOME/Applications"

echo "Installing ImageJ..."
rm -rf "$HOME/Applications/ImageJ.app"
ditto "$APP_SOURCE" "$HOME/Applications/ImageJ.app"

echo "ImageJ installed successfully."

mkdir -p ../"ECHO Images" ../results ../ImageJ/GPM/images ../ImageJ/GPM/results
