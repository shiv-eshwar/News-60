import React, { useEffect, useState } from "react";
import { getNews } from "../services/api";
import { NewsCard, CategoriesBar } from "../components";
import { categories } from "../constants";

const NewsFeed = () => {
    const [news, setNews] = useState([]);
    const [category, setCategory] = useState("all");
    const [page, setPage] = useState(1);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState(null);
    const [hasMore, setHasMore] = useState(true);

    useEffect(() => {
        const fetchNews = async () => {
            try {
                setLoading(true);
                const data = await getNews(category, page);
                if (data.length === 0) {
                    setHasMore(false);
                }
                setNews((prevNews) => (page === 1 ? data : [...prevNews, ...data]));
                setError(null);
            } catch (err) {
                setError("Failed to fetch news. Please try again later.");
                console.error(err);
            } finally {
                setLoading(false);
            }
        };

        fetchNews();
    }, [category, page]);

    const handleCategoryChange = (newCategory) => {
        if (newCategory !== category) {
            setCategory(newCategory);
            setPage(1);
            setNews([]);
            setHasMore(true);
        }
    };

    const loadMore = () => {
        if (!loading && hasMore) {
            setPage((prevPage) => prevPage + 1);
        }
    };

    return (
        <div className="container mx-auto p-4 sm:p-6 lg:p-8">
            <CategoriesBar categories={categories} active={category} onChange={handleCategoryChange} />
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-8 mt-6">
                {news.map((article, index) => (
                    <NewsCard key={`${article._id}-${index}`} article={article} />
                ))}
            </div>

            {loading && (
                <div className="text-center py-8">
                    <p className="text-lg font-semibold">Loading news...</p>
                </div>
            )}

            {error && (
                <div className="text-center py-8">
                    <p className="text-lg font-semibold text-red-600">{error}</p>
                </div>
            )}

            {!loading && hasMore && news.length > 0 && (
                <div className="text-center py-8">
                    <button
                        onClick={loadMore}
                        className="bg-indigo-600 text-white font-bold py-2 px-4 rounded-full hover:bg-indigo-700 transition duration-300"
                    >
                        Load More
                    </button>
                </div>
            )}
        </div>
    );
};

export default NewsFeed;
