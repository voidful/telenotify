from setuptools import setup, find_packages

with open('requirements.txt') as f:
    required = f.read().splitlines()

setup(
    name='telenotify',
    version='0.0.3',
    description='Preview job outcomes and send Telegram notifications',
    url='https://github.com/voidful/telenotify',
    author='Voidful',
    author_email='voidful.stack@gmail.com',
    long_description=open("README.md", encoding="utf8").read(),
    long_description_content_type="text/markdown",
    python_requires='>=3.10',
    classifiers=[
        'Development Status :: 4 - Beta',
        "License :: OSI Approved :: Apache Software License",
        "Programming Language :: Python"
    ],
    license="Apache",
    keywords='telegram',
    packages=find_packages(),
    install_requires=required,
    zip_safe=False,
)
